"""Activity window CRUD, validation, duplicate protection and overrides."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.enums import ActivityStatus, SourceKind, SyncStatus
from app.models import (
    ActivityFieldOverride,
    ActivityWindow,
    Country,
    Customer,
    Project,
    Region,
    Rig,
    RigOwner,
    ServiceCompany,
    SourceSystem,
)
from app.models.companies import ServiceType
from app.schemas import ActivityCreate, ActivityUpdate
from app.services.errors import ConflictError, NotFoundError, ValidationError

TRACKED_FIELDS = (
    "title",
    "region_id",
    "country_id",
    "customer_id",
    "rig_id",
    "project_id",
    "service_company_id",
    "service_company_ids",
    "start_date",
    "end_date",
    "status",
    "notes",
    "service_type_ids",
)

# Reserved non-operational Rig placeholder approved under RD-02. Only this exact
# code is exempt from same-rig overlap validation; real rigs remain validated.
PLACEHOLDER_RIG_CODE = "UNASSIGNED"


def _activity_options():
    return (
        selectinload(ActivityWindow.region),
        selectinload(ActivityWindow.country),
        selectinload(ActivityWindow.customer),
        selectinload(ActivityWindow.rig),
        selectinload(ActivityWindow.project),
        selectinload(ActivityWindow.service_company).selectinload(
            ServiceCompany.service_types
        ),
        selectinload(ActivityWindow.service_companies).selectinload(
            ServiceCompany.service_types
        ),
        selectinload(ActivityWindow.service_types),
        selectinload(ActivityWindow.source_system),
        selectinload(ActivityWindow.field_overrides),
    )


def get_activity(db: Session, activity_id: int) -> ActivityWindow:
    activity = db.scalar(
        select(ActivityWindow)
        .options(*_activity_options())
        .where(ActivityWindow.id == activity_id)
    )
    if activity is None:
        raise NotFoundError("Activity window not found")
    return activity


def list_activities(
    db: Session,
    *,
    region_id: int | None = None,
    country_id: int | None = None,
    customer_id: int | None = None,
    rig_id: int | None = None,
    project_id: int | None = None,
    company_id: int | None = None,
    service_type_id: int | None = None,
    status: ActivityStatus | None = None,
    sync_status: SyncStatus | None = None,
    q: str | None = None,
    start: date | None = None,
    end: date | None = None,
    limit: int = 2000,
) -> list[ActivityWindow]:
    stmt = (
        select(ActivityWindow)
        .join(
            ServiceCompany,
            ActivityWindow.service_company_id == ServiceCompany.id,
        )
        .options(*_activity_options())
        .order_by(
            ServiceCompany.sort_order,
            ServiceCompany.name,
            ActivityWindow.start_date,
            ActivityWindow.id,
        )
        .limit(min(max(limit, 1), 5000))
    )

    if region_id:
        stmt = stmt.where(ActivityWindow.region_id == region_id)
    if country_id:
        stmt = stmt.where(ActivityWindow.country_id == country_id)
    if customer_id:
        stmt = stmt.where(ActivityWindow.customer_id == customer_id)
    if rig_id:
        stmt = stmt.where(ActivityWindow.rig_id == rig_id)
    if project_id:
        stmt = stmt.where(ActivityWindow.project_id == project_id)
    if company_id:
        stmt = stmt.where(
            or_(
                ActivityWindow.service_company_id == company_id,
                ActivityWindow.service_companies.any(
                    ServiceCompany.id == company_id
                ),
            )
        )
    if status:
        stmt = stmt.where(ActivityWindow.status == status)
    if sync_status:
        stmt = stmt.where(ActivityWindow.sync_status == sync_status)
    if service_type_id:
        stmt = stmt.where(
            ActivityWindow.service_types.any(ServiceType.id == service_type_id)
        )
    if start:
        stmt = stmt.where(ActivityWindow.end_date >= start)
    if end:
        stmt = stmt.where(ActivityWindow.start_date <= end)
    if q and q.strip():
        needle = (
            q.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        like = f"%{needle}%"

        def matches(column):
            return column.ilike(like, escape="\\")

        stmt = stmt.where(
            or_(
                matches(ActivityWindow.title),
                matches(ActivityWindow.notes),
                matches(ActivityWindow.gad_activity_id),
                matches(ActivityWindow.external_source_id),
                ActivityWindow.rig.has(
                    or_(
                        matches(Rig.name),
                        matches(Rig.contractor),
                        matches(Rig.rig_type),
                        matches(Rig.location),
                        Rig.rig_owner.has(matches(RigOwner.name)),
                    )
                ),
                ActivityWindow.project.has(matches(Project.name)),
                ActivityWindow.customer.has(matches(Customer.name)),
                ActivityWindow.service_company.has(matches(ServiceCompany.name)),
                ActivityWindow.service_companies.any(
                    matches(ServiceCompany.name)
                ),
            )
        )

    return list(db.scalars(stmt).unique().all())


def _get_source_system(db: Session, code: str) -> SourceSystem:
    source = db.scalar(
        select(SourceSystem).where(
            SourceSystem.code == code.strip().upper()
        )
    )
    if source is None:
        raise ValidationError(f"Unknown source system '{code}'")
    return source


def _get_service_types(
    db: Session,
    service_type_ids: list[int],
    companies: list[ServiceCompany],
    *,
    existing_type_ids: set[int] | None = None,
) -> list[ServiceType]:
    ids = sorted(set(service_type_ids))
    if not ids:
        raise ValidationError("At least one service type is required")

    types = list(
        db.scalars(select(ServiceType).where(ServiceType.id.in_(ids))).all()
    )
    if len(types) != len(ids):
        raise ValidationError("One or more service types do not exist")

    offered: set[int] = set()
    for company in companies:
        offered.update(service_type.id for service_type in company.service_types)
    if not offered:
        raise ValidationError(
            "The selected service companies have no configured service types. "
            "Configure the company directory first."
        )
    # Existing activity links are preserved even when a company no longer
    # offers that service type. They stay visible and removable in the UI;
    # only newly introduced unoffered types are rejected.
    grandfathered = set(existing_type_ids or ())
    missing = sorted(set(ids) - offered - grandfathered)
    if missing:
        names = ", ".join(
            service_type.code
            for service_type in types
            if service_type.id in missing
        )
        company_names = ", ".join(company.name for company in companies)
        raise ValidationError(
            f"{company_names} does not offer: {names}. "
            "Update the company directory or choose different services."
        )
    return sorted(types, key=lambda item: (item.sort_order, item.code))


def _resolve_companies(
    db: Session,
    primary_company_id: int | None,
    company_ids: list[int] | None,
) -> tuple[ServiceCompany, list[ServiceCompany]]:
    requested = [company_id for company_id in (company_ids or []) if company_id]
    if primary_company_id is not None:
        requested.insert(0, primary_company_id)
    unique_ids = list(dict.fromkeys(requested))
    if not unique_ids:
        raise ValidationError("At least one service company is required")

    companies = list(
        db.scalars(
            select(ServiceCompany)
            .options(selectinload(ServiceCompany.service_types))
            .where(ServiceCompany.id.in_(unique_ids))
        )
        .unique()
        .all()
    )
    by_id = {company.id: company for company in companies}
    missing = [company_id for company_id in unique_ids if company_id not in by_id]
    if missing:
        raise ValidationError("One or more service companies do not exist")

    primary = (
        by_id[primary_company_id]
        if primary_company_id is not None
        else companies[0]
    )
    ordered = [primary] + sorted(
        (company for company in companies if company.id != primary.id),
        key=lambda company: (company.sort_order, company.name),
    )
    return primary, ordered


def _validate_dimensions(
    db: Session,
    *,
    region_id: int,
    country_id: int,
    customer_id: int | None,
    rig_id: int,
    project_id: int | None,
    service_company_id: int | None,
    service_company_ids: list[int] | None = None,
    existing_activity: ActivityWindow | None = None,
) -> tuple[
    Region,
    Country,
    Customer | None,
    Rig,
    Project | None,
    ServiceCompany,
    list[ServiceCompany],
]:
    region = db.get(Region, region_id)
    country = db.get(Country, country_id)
    rig = db.get(Rig, rig_id)
    company, companies = _resolve_companies(
        db, service_company_id, service_company_ids
    )

    if region is None:
        raise ValidationError("Region not found")
    if country is None:
        raise ValidationError("Country not found")
    if rig is None:
        raise ValidationError("Rig not found")

    if country.region_id != region.id:
        raise ValidationError("Country does not belong to the selected region")
    if rig.country_id != country.id:
        raise ValidationError("Rig does not match the selected country")

    customer: Customer | None
    if customer_id is None:
        if rig.customer_id is not None:
            # Grandfather a historical record that already stored no customer
            # on the same assigned rig; clearing a linked customer is rejected.
            if not (
                existing_activity is not None
                and existing_activity.rig_id == rig.id
                and existing_activity.customer_id is None
            ):
                owner = rig.customer.name if rig.customer else "a customer"
                raise ValidationError(
                    f"Customer cannot be cleared while the selected rig "
                    f"'{rig.name}' belongs to {owner}. Clear Rig or select a "
                    "rig without a customer first."
                )
            customer = None
        else:
            customer = rig.customer
    else:
        customer = db.get(Customer, customer_id)
        if customer is None:
            raise ValidationError("Customer not found")
        if customer.country_id != country.id:
            raise ValidationError(
                "Customer does not belong to the selected country"
            )
        if rig.customer_id is not None and rig.customer_id != customer.id:
            raise ValidationError("Rig does not match the selected customer")

    project: Project | None = None
    if project_id is not None:
        project = db.get(Project, project_id)
        if project is None:
            raise ValidationError("Project not found")
        if project.rig_id != rig.id:
            raise ValidationError("Project does not match the selected rig")
        if customer is None:
            customer = project.customer
        elif project.customer_id != customer.id:
            raise ValidationError(
                "Project does not match the selected customer"
            )

    existing_rig_id = existing_activity.rig_id if existing_activity else None
    existing_customer_id = (
        existing_activity.customer_id if existing_activity else None
    )
    existing_project_id = (
        existing_activity.project_id if existing_activity else None
    )
    existing_company_ids: set[int] = set()
    if existing_activity is not None:
        existing_company_ids = {
            item.id for item in existing_activity.service_companies
        }
        if existing_activity.service_company_id is not None:
            existing_company_ids.add(existing_activity.service_company_id)

    if not rig.is_active and rig.id != existing_rig_id:
        raise ValidationError(
            f"Rig '{rig.name}' is inactive and cannot be newly linked. "
            "Select an active rig instead."
        )
    if (
        customer is not None
        and not customer.is_active
        and customer.id != existing_customer_id
    ):
        raise ValidationError(
            f"Customer '{customer.name}' is inactive and cannot be newly "
            "linked. Select an active customer or leave it blank."
        )
    if (
        project is not None
        and not project.is_active
        and project.id != existing_project_id
    ):
        raise ValidationError(
            f"Project '{project.name}' is inactive and cannot be newly "
            "linked. Select an active project or leave it blank."
        )
    for linked_company in companies:
        if (
            not linked_company.is_active
            and linked_company.id not in existing_company_ids
        ):
            raise ValidationError(
                f"Service company '{linked_company.name}' is inactive and "
                "cannot be newly linked. Select an active company instead."
            )

    return region, country, customer, rig, project, company, companies


def _check_duplicate(
    db: Session,
    source_system_id: int,
    external_source_id: str | None,
    *,
    exclude_activity_id: int | None = None,
) -> None:
    if not external_source_id:
        return
    stmt = select(ActivityWindow).where(
        ActivityWindow.source_system_id == source_system_id,
        ActivityWindow.external_source_id == external_source_id,
    )
    if exclude_activity_id:
        stmt = stmt.where(ActivityWindow.id != exclude_activity_id)
    existing = db.scalar(stmt)
    if existing is not None:
        raise ConflictError(
            "An activity with this Source System + External Source ID "
            f"already exists ({existing.gad_activity_id})."
        )


def _check_rig_overlap(
    db: Session,
    *,
    rig: Rig,
    start_date: date,
    end_date: date,
    exclude_activity_id: int | None = None,
) -> None:
    if rig.code == PLACEHOLDER_RIG_CODE:
        return
    stmt = (
        select(ActivityWindow)
        .where(
            ActivityWindow.rig_id == rig.id,
            ActivityWindow.start_date <= end_date,
            ActivityWindow.end_date >= start_date,
        )
        .order_by(ActivityWindow.start_date, ActivityWindow.id)
    )
    if exclude_activity_id is not None:
        stmt = stmt.where(ActivityWindow.id != exclude_activity_id)
    conflicts = list(db.scalars(stmt).all())
    if not conflicts:
        return

    conflict_rows = [
        {
            "activity_id": item.id,
            "gad_activity_id": item.gad_activity_id,
            "title": item.title,
            "start_date": item.start_date.isoformat(),
            "end_date": item.end_date.isoformat(),
        }
        for item in conflicts
    ]
    summary = "; ".join(
        f"{row['gad_activity_id']} — {row['title']} "
        f"({row['start_date']} to {row['end_date']})"
        for row in conflict_rows
    )
    raise ConflictError(
        f"Rig '{rig.name}' already has a scheduled activity in this date "
        f"range ({start_date.isoformat()} to {end_date.isoformat()}): {summary}. "
        "Choose non-overlapping dates or a different rig.",
        extra={
            "code": "RIG_OVERLAP",
            "rig_id": rig.id,
            "rig_name": rig.name,
            "conflicts": conflict_rows,
        },
    )


def _serialise(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if hasattr(value, "value"):
        return value.value
    return value


def _source_value(activity: ActivityWindow, field_name: str, old_value: Any) -> Any:
    payload = activity.source_payload
    if isinstance(payload, dict) and field_name in payload:
        return payload[field_name]
    return _serialise(old_value)


def _record_override(
    db: Session,
    activity: ActivityWindow,
    field_name: str,
    source_value: Any,
    override_value: Any,
) -> None:
    existing = db.scalar(
        select(ActivityFieldOverride).where(
            ActivityFieldOverride.activity_id == activity.id,
            ActivityFieldOverride.field_name == field_name,
        )
    )
    if existing is None:
        override = ActivityFieldOverride(
            activity_id=activity.id,
            field_name=field_name,
            source_value=source_value,
            override_value=override_value,
            overridden_by="local-user",
        )
        db.add(override)
        # The session does not expire on commit; keep the already-loaded
        # collection coherent so the saved response reports the new count.
        if "field_overrides" in activity.__dict__:
            activity.field_overrides.append(override)
    else:
        # Keep the first captured source evidence, but track the latest local value.
        if existing.source_value is None:
            existing.source_value = source_value
        existing.override_value = override_value
        existing.overridden_at = datetime.now(timezone.utc)

    activity.sync_status = SyncStatus.OVERRIDDEN
    activity.is_manually_verified = True


def _apply_create(db: Session, payload: ActivityCreate) -> ActivityWindow:
    source = _get_source_system(db, payload.source_system_code)
    if source.kind == SourceKind.MANUAL and payload.external_source_id:
        raise ValidationError(
            "Manual activities cannot have an External Source ID"
        )
    if source.kind != SourceKind.MANUAL and not payload.external_source_id:
        raise ValidationError(
            "External Source ID is required for sourced activities"
        )

    (
        region,
        country,
        customer,
        rig,
        project,
        company,
        companies,
    ) = _validate_dimensions(
        db,
        region_id=payload.region_id,
        country_id=payload.country_id,
        customer_id=payload.customer_id,
        rig_id=payload.rig_id,
        project_id=payload.project_id,
        service_company_id=payload.service_company_id,
        service_company_ids=payload.service_company_ids,
    )
    service_types = _get_service_types(db, payload.service_type_ids, companies)

    if payload.end_date < payload.start_date:
        raise ValidationError("End date must be on or after start date")

    _check_duplicate(db, source.id, payload.external_source_id)
    _check_rig_overlap(
        db,
        rig=rig,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )

    title = (payload.title or "").strip()
    if not title:
        codes = "/".join(service_type.code for service_type in service_types)
        title = f"{codes} — {rig.name}"

    if source.kind == SourceKind.MANUAL:
        sync_status = SyncStatus.MANUAL
    elif payload.last_synced_at is not None:
        sync_status = SyncStatus.SYNCED
    else:
        sync_status = SyncStatus.PENDING_REVIEW

    activity = ActivityWindow(
        gad_activity_id=f"GAD-{uuid.uuid4().hex[:10].upper()}",
        title=title,
        region_id=region.id,
        country_id=country.id,
        customer_id=customer.id if customer else None,
        rig_id=rig.id,
        project_id=project.id if project else None,
        service_company_id=company.id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status=payload.status,
        notes=payload.notes,
        source_system_id=source.id,
        external_source_id=payload.external_source_id,
        source_status=payload.source_status,
        source_confidence=payload.source_confidence,
        source_url=payload.source_url,
        source_version=payload.source_version,
        source_observed_at=payload.source_observed_at,
        source_payload=payload.source_payload,
        last_synced_at=payload.last_synced_at,
        sync_status=sync_status,
        is_manually_verified=payload.is_manually_verified,
    )
    activity.service_types = service_types
    activity.service_companies = companies
    activity.service_company = company
    db.add(activity)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "The activity violates a uniqueness constraint. "
            "Check the Source System + External Source ID pair."
        ) from exc
    return get_activity(db, activity.id)


def create_activity(db: Session, payload: ActivityCreate) -> ActivityWindow:
    return _apply_create(db, payload)


def update_activity(
    db: Session, activity_id: int, payload: ActivityUpdate
) -> ActivityWindow:
    activity = get_activity(db, activity_id)
    update_data = payload.model_dump(exclude_unset=True)

    # Resolve dimensions using the incoming values layered over existing ones.
    existing_company_ids = [item.id for item in activity.service_companies] or [
        activity.service_company_id
    ]
    company_ids = update_data.get("service_company_ids")
    if company_ids is None:
        company_ids = list(existing_company_ids)
        if (
            "service_company_id" in update_data
            and update_data["service_company_id"] is not None
        ):
            company_ids = list(
                dict.fromkeys(
                    [update_data["service_company_id"], *existing_company_ids]
                )
            )
    if "service_company_id" in update_data:
        primary_id = update_data["service_company_id"]
    elif company_ids:
        primary_id = (
            activity.service_company_id
            if activity.service_company_id in company_ids
            else company_ids[0]
        )
    else:
        primary_id = activity.service_company_id

    dimension_fields = {
        "region_id",
        "country_id",
        "customer_id",
        "rig_id",
        "project_id",
        "service_company_id",
    }
    dimensions = {
        field: update_data.get(field, getattr(activity, field))
        for field in dimension_fields
    }
    dimensions["service_company_id"] = primary_id
    dimensions["service_company_ids"] = company_ids
    (
        region,
        country,
        customer,
        rig,
        project,
        company,
        companies,
    ) = _validate_dimensions(db, **dimensions, existing_activity=activity)

    old_company_ids = sorted(existing_company_ids)
    new_company_ids = sorted(item.id for item in companies)
    company_changed = (
        old_company_ids != new_company_ids
        or company.id != activity.service_company_id
    )

    # Determine final service types.
    existing_type_ids = {
        service_type.id for service_type in activity.service_types
    }
    if "service_type_ids" in update_data:
        if payload.service_type_ids is None:
            raise ValidationError("service_type_ids cannot be null")
        service_types = _get_service_types(
            db,
            payload.service_type_ids,
            companies,
            existing_type_ids=existing_type_ids,
        )
    elif company_changed:
        service_types = _get_service_types(
            db,
            [service_type.id for service_type in activity.service_types],
            companies,
            existing_type_ids=existing_type_ids,
        )
    else:
        service_types = list(activity.service_types)

    start_date = update_data.get("start_date", activity.start_date)
    end_date = update_data.get("end_date", activity.end_date)
    if end_date < start_date:
        raise ValidationError("End date must be on or after start date")

    # Source system / external ID consistency.
    source = activity.source_system
    if "source_system_code" in update_data and payload.source_system_code:
        source = _get_source_system(db, payload.source_system_code)
        activity.source_system_id = source.id
        activity.source_system = source

    if "external_source_id" in update_data:
        activity.external_source_id = update_data["external_source_id"]

    if source.kind == SourceKind.MANUAL:
        if activity.external_source_id:
            if "external_source_id" in update_data:
                raise ValidationError(
                    "Manual activities cannot have an External Source ID"
                )
            activity.external_source_id = None
        activity.sync_status = SyncStatus.MANUAL
    else:
        if not activity.external_source_id:
            raise ValidationError(
                "External Source ID is required for sourced activities"
            )

    _check_duplicate(
        db,
        source.id,
        activity.external_source_id,
        exclude_activity_id=activity.id,
    )
    schedule_changed = (
        rig.id != activity.rig_id
        or start_date != activity.start_date
        or end_date != activity.end_date
    )
    if schedule_changed:
        _check_rig_overlap(
            db,
            rig=rig,
            start_date=start_date,
            end_date=end_date,
            exclude_activity_id=activity.id,
        )

    is_sourced = source.kind != SourceKind.MANUAL

    # Capture overrides before applying tracked scalar changes.
    scalar_fields = (
        "title",
        "region_id",
        "country_id",
        "customer_id",
        "rig_id",
        "project_id",
        "service_company_id",
        "start_date",
        "end_date",
        "status",
        "notes",
    )
    resolved_values = {
        "customer_id": customer.id if customer else None,
        "project_id": project.id if project else None,
        "service_company_id": company.id,
    }
    for field in scalar_fields:
        if field not in update_data:
            continue
        new_value = resolved_values.get(field, update_data[field])
        old_value = getattr(activity, field)
        if field in ("title", "notes"):
            if isinstance(new_value, str):
                new_value = new_value.strip() or None
            if field == "title" and new_value is None:
                raise ValidationError("Title cannot be empty")
        if new_value == old_value:
            continue
        if is_sourced:
            _record_override(
                db,
                activity,
                field,
                _source_value(activity, field, old_value),
                _serialise(new_value),
            )
        setattr(activity, field, new_value)

    # Keep the activity aligned with verified rig/customer/project relations.
    # Assign the relationship objects as well: the session has
    # expire_on_commit=False, so stale relationship attributes would otherwise
    # survive an FK-only update into the response.
    activity.region_id = region.id
    activity.country_id = country.id
    activity.rig_id = rig.id
    activity.customer_id = customer.id if customer else None
    activity.project_id = project.id if project else None
    activity.service_company_id = company.id
    activity.service_company = company
    activity.region = region
    activity.country = country
    activity.customer = customer
    activity.rig = rig
    activity.project = project

    # Service type changes are tracked as one logical field.
    old_type_ids = sorted(service_type.id for service_type in activity.service_types)
    new_type_ids = sorted(service_type.id for service_type in service_types)
    if old_type_ids != new_type_ids:
        if is_sourced:
            old_codes = sorted(
                service_type.code for service_type in activity.service_types
            )
            new_codes = sorted(service_type.code for service_type in service_types)
            _record_override(
                db,
                activity,
                "service_type_ids",
                _source_value(activity, "service_type_ids", old_codes),
                new_codes,
            )
        activity.service_types = service_types

    # Multi-company membership is tracked as one logical field.
    old_company_codes = sorted(
        service_company.code for service_company in activity.service_companies
    )
    new_company_codes = sorted(item.code for item in companies)
    if old_company_codes != new_company_codes:
        if is_sourced:
            _record_override(
                db,
                activity,
                "service_company_ids",
                _source_value(activity, "service_company_ids", old_company_codes),
                new_company_codes,
            )
    activity.service_companies = companies

    # Source metadata is applied only when explicitly supplied.
    metadata_fields = (
        "source_status",
        "source_confidence",
        "source_url",
        "source_version",
        "source_observed_at",
        "source_payload",
        "last_synced_at",
    )
    for field in metadata_fields:
        if field in update_data:
            setattr(activity, field, update_data[field])

    if "is_manually_verified" in update_data:
        activity.is_manually_verified = bool(update_data["is_manually_verified"])

    # Keep sync status coherent across manual/sourced transitions.
    if source.kind == SourceKind.MANUAL:
        activity.sync_status = SyncStatus.MANUAL
    elif activity.sync_status == SyncStatus.MANUAL:
        activity.sync_status = (
            SyncStatus.SYNCED
            if activity.last_synced_at is not None
            else SyncStatus.PENDING_REVIEW
        )

    db.commit()
    return get_activity(db, activity_id)


def delete_activity(db: Session, activity_id: int) -> None:
    activity = get_activity(db, activity_id)
    db.delete(activity)
    db.commit()


def list_overrides(db: Session, activity_id: int) -> list[ActivityFieldOverride]:
    if db.get(ActivityWindow, activity_id) is None:
        raise NotFoundError("Activity window not found")
    return list(
        db.scalars(
            select(ActivityFieldOverride)
            .where(ActivityFieldOverride.activity_id == activity_id)
            .order_by(ActivityFieldOverride.field_name)
        ).all()
    )
