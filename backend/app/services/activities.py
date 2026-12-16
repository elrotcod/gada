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
    "start_date",
    "end_date",
    "status",
    "notes",
    "service_type_ids",
)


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
        stmt = stmt.where(ActivityWindow.service_company_id == company_id)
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
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                ActivityWindow.title.ilike(like),
                ActivityWindow.notes.ilike(like),
                ActivityWindow.gad_activity_id.ilike(like),
                ActivityWindow.external_source_id.ilike(like),
                ActivityWindow.rig.has(Rig.name.ilike(like)),
                ActivityWindow.project.has(Project.name.ilike(like)),
                ActivityWindow.customer.has(Customer.name.ilike(like)),
                ActivityWindow.service_company.has(
                    ServiceCompany.name.ilike(like)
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
    db: Session, service_type_ids: list[int], company: ServiceCompany
) -> list[ServiceType]:
    ids = sorted(set(service_type_ids))
    if not ids:
        raise ValidationError("At least one service type is required")

    types = list(
        db.scalars(select(ServiceType).where(ServiceType.id.in_(ids))).all()
    )
    if len(types) != len(ids):
        raise ValidationError("One or more service types do not exist")

    offered = {service_type.id for service_type in company.service_types}
    if not offered:
        raise ValidationError(
            f"{company.name} has no configured service types. "
            "Configure the company directory first."
        )
    missing = sorted(set(ids) - offered)
    if missing:
        names = ", ".join(
            service_type.code
            for service_type in types
            if service_type.id in missing
        )
        raise ValidationError(
            f"{company.name} does not offer: {names}. "
            "Update the company directory or choose different services."
        )
    return sorted(types, key=lambda item: (item.sort_order, item.code))


def _validate_dimensions(
    db: Session,
    *,
    region_id: int,
    country_id: int,
    customer_id: int,
    rig_id: int,
    project_id: int,
    service_company_id: int,
) -> tuple[Region, Country, Customer, Rig, Project, ServiceCompany]:
    region = db.get(Region, region_id)
    country = db.get(Country, country_id)
    customer = db.get(Customer, customer_id)
    rig = db.get(Rig, rig_id)
    project = db.get(Project, project_id)
    company = db.scalar(
        select(ServiceCompany)
        .options(selectinload(ServiceCompany.service_types))
        .where(ServiceCompany.id == service_company_id)
    )

    if region is None:
        raise ValidationError("Region not found")
    if country is None:
        raise ValidationError("Country not found")
    if customer is None:
        raise ValidationError("Customer not found")
    if rig is None:
        raise ValidationError("Rig not found")
    if project is None:
        raise ValidationError("Project not found")
    if company is None:
        raise ValidationError("Service company not found")

    if country.region_id != region.id:
        raise ValidationError("Country does not belong to the selected region")
    if customer.country_id != country.id:
        raise ValidationError("Customer does not belong to the selected country")
    if rig.customer_id != customer.id or rig.country_id != country.id:
        raise ValidationError("Rig does not match the selected customer/country")
    if project.rig_id != rig.id or project.customer_id != customer.id:
        raise ValidationError("Project does not match the selected rig/customer")

    return region, country, customer, rig, project, company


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
        db.add(
            ActivityFieldOverride(
                activity_id=activity.id,
                field_name=field_name,
                source_value=source_value,
                override_value=override_value,
                overridden_by="local-user",
            )
        )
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
    ) = _validate_dimensions(
        db,
        region_id=payload.region_id,
        country_id=payload.country_id,
        customer_id=payload.customer_id,
        rig_id=payload.rig_id,
        project_id=payload.project_id,
        service_company_id=payload.service_company_id,
    )
    service_types = _get_service_types(db, payload.service_type_ids, company)

    if payload.end_date < payload.start_date:
        raise ValidationError("End date must be on or after start date")

    _check_duplicate(db, source.id, payload.external_source_id)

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
        customer_id=customer.id,
        rig_id=rig.id,
        project_id=project.id,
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
    (
        region,
        country,
        customer,
        rig,
        project,
        company,
    ) = _validate_dimensions(db, **dimensions)

    company_changed = company.id != activity.service_company_id

    # Determine final service types.
    if "service_type_ids" in update_data:
        if payload.service_type_ids is None:
            raise ValidationError("service_type_ids cannot be null")
        service_types = _get_service_types(db, payload.service_type_ids, company)
    elif company_changed:
        service_types = _get_service_types(
            db,
            [service_type.id for service_type in activity.service_types],
            company,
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
    for field in scalar_fields:
        if field not in update_data:
            continue
        new_value = update_data[field]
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
