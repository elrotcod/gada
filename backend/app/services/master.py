"""Master directory CRUD with duplicate prevention.

The directories are deliberately append-friendly: a missing rig, customer or
owner can be added from the New Activity workflow, but an existing name or code
is rejected instead of silently creating a second record. Verification fields
are carried through unchanged so an UNVERIFIED quick-add never masquerades as a
verified record.
"""

from __future__ import annotations

import re

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.enums import VerificationStatus
from app.models import ActivityWindow, Country, Customer, Project, Rig, RigOwner
from app.models.companies import ServiceType
from app.schemas import (
    CustomerCreate,
    CustomerUpdate,
    ProjectCreate,
    ProjectUpdate,
    RigCreate,
    RigOwnerCreate,
    RigOwnerUpdate,
    RigUpdate,
    ServiceTypeCreate,
)
from app.services.errors import ConflictError, NotFoundError, ValidationError


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _slug(
    db: Session,
    model,
    name: str,
    *,
    current_id: int | None = None,
    max_length: int = 48,
) -> str:
    base = re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")[:max_length]
    base = base or "RECORD"
    candidate = base
    suffix = 2
    while True:
        stmt = select(model).where(model.code == candidate)
        if current_id is not None:
            stmt = stmt.where(model.id != current_id)
        if db.scalar(stmt) is None:
            return candidate
        candidate = f"{base[: max_length - 4]}-{suffix}"
        suffix += 1


def _duplicate_name(db: Session, model, name: str, *, current_id: int | None = None):
    stmt = select(model).where(model.name.ilike(name.strip()))
    if current_id is not None:
        stmt = stmt.where(model.id != current_id)
    return db.scalar(stmt)


def _duplicate_code(db: Session, model, code: str, *, current_id: int | None = None):
    stmt = select(model).where(func.lower(model.code) == code.strip().lower())
    if current_id is not None:
        stmt = stmt.where(model.id != current_id)
    return db.scalar(stmt)


def _validate_verification_update(record, data: dict) -> None:
    status = data.get("verification_status", record.verification_status)
    website = (
        _clean(data["website"]) if "website" in data else _clean(record.website)
    )
    source_url = (
        _clean(data["source_url"])
        if "source_url" in data
        else _clean(record.source_url)
    )
    if status == VerificationStatus.VERIFIED and not (website or source_url):
        raise ValidationError(
            "A VERIFIED record requires a source_url or website as evidence"
        )


def _apply_verification(record, data: dict) -> None:
    _validate_verification_update(record, data)
    for field in ("website", "source_url", "notes"):
        if field in data:
            setattr(record, field, _clean(data[field]))
    if "verification_status" in data:
        record.verification_status = data["verification_status"]
    if "last_verified_at" in data:
        record.last_verified_at = data["last_verified_at"]


def _require_country(db: Session, country_id: int | None) -> Country | None:
    if country_id is None:
        return None
    country = db.get(Country, country_id)
    if country is None:
        raise ValidationError("Country not found")
    return country


def _require_customer(db: Session, customer_id: int | None) -> Customer | None:
    if customer_id is None:
        return None
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise ValidationError("Customer not found")
    return customer


def _require_owner(db: Session, owner_id: int | None) -> RigOwner | None:
    if owner_id is None:
        return None
    owner = db.get(RigOwner, owner_id)
    if owner is None:
        raise ValidationError("Rig owner not found")
    return owner


def _require_rig(db: Session, rig_id: int | None) -> Rig:
    if rig_id is None:
        raise ValidationError("Rig is required")
    rig = db.get(Rig, rig_id)
    if rig is None:
        raise ValidationError("Rig not found")
    return rig


def _require_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found")
    return project


def _validate_project_links(
    db: Session, rig_id: int | None, customer_id: int | None
) -> tuple[Rig, Customer]:
    rig = _require_rig(db, rig_id)
    customer = _require_customer(db, customer_id)
    if customer is None:
        raise ValidationError("Customer is required")
    if customer.country_id != rig.country_id:
        raise ValidationError(
            "Project customer does not belong to the selected rig country"
        )
    if rig.customer_id is not None and rig.customer_id != customer.id:
        raise ValidationError("Project customer must match the rig's linked customer")
    return rig, customer


def _rig_has_references(db: Session, rig_id: int) -> bool:
    project_count = db.scalar(
        select(func.count(Project.id)).where(Project.rig_id == rig_id)
    )
    activity_count = db.scalar(
        select(func.count(ActivityWindow.id)).where(
            ActivityWindow.rig_id == rig_id
        )
    )
    return bool(project_count or activity_count)


def _customer_has_references(db: Session, customer_id: int) -> bool:
    rig_count = db.scalar(
        select(func.count(Rig.id)).where(Rig.customer_id == customer_id)
    )
    project_count = db.scalar(
        select(func.count(Project.id)).where(Project.customer_id == customer_id)
    )
    activity_count = db.scalar(
        select(func.count(ActivityWindow.id)).where(
            ActivityWindow.customer_id == customer_id
        )
    )
    return bool(rig_count or project_count or activity_count)


def _project_has_activities(db: Session, project_id: int) -> bool:
    return bool(
        db.scalar(
            select(func.count(ActivityWindow.id)).where(
                ActivityWindow.project_id == project_id
            )
        )
    )


def _verification_values(payload) -> dict:
    return {
        "website": _clean(payload.website),
        "source_url": _clean(payload.source_url),
        "verification_status": payload.verification_status,
        "last_verified_at": payload.last_verified_at,
        "notes": _clean(payload.notes),
    }


# ---------------------------------------------------------------------------
# Rig owners / drilling contractors
# ---------------------------------------------------------------------------


def list_rig_owners(
    db: Session, *, q: str | None = None, country_id: int | None = None
) -> list[RigOwner]:
    stmt = select(RigOwner).options(selectinload(RigOwner.country))
    if country_id:
        stmt = stmt.where(RigOwner.country_id == country_id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(RigOwner.name.ilike(like), RigOwner.code.ilike(like))
        )
    return list(db.scalars(stmt.order_by(RigOwner.name)).all())


def create_rig_owner(db: Session, payload: RigOwnerCreate) -> RigOwner:
    _require_country(db, payload.country_id)
    name = payload.name.strip()
    existing = _duplicate_name(db, RigOwner, name)
    if existing is not None:
        raise ConflictError(
            f"A rig owner named '{existing.name}' already exists "
            f"(code {existing.code})."
        )
    code = (payload.code or "").strip() or _slug(db, RigOwner, name)
    if db.scalar(select(RigOwner).where(RigOwner.code == code)) is not None:
        raise ConflictError(f"Rig owner code '{code}' already exists.")
    owner = RigOwner(
        code=code,
        name=name,
        country_id=payload.country_id,
        is_active=payload.is_active,
        **_verification_values(payload),
    )
    db.add(owner)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Rig owner conflicts with an existing record.") from exc
    return owner


def get_rig_owner(db: Session, owner_id: int) -> RigOwner:
    owner = db.get(RigOwner, owner_id)
    if owner is None:
        raise NotFoundError("Rig owner not found")
    return owner


def update_rig_owner(
    db: Session, owner_id: int, payload: RigOwnerUpdate
) -> RigOwner:
    owner = get_rig_owner(db, owner_id)
    data = payload.model_dump(exclude_unset=True)
    _validate_verification_update(owner, data)

    if "name" in data:
        name = (data["name"] or "").strip()
        if not name:
            raise ValidationError("Rig owner name is required")
        existing = _duplicate_name(
            db, RigOwner, name, current_id=owner.id
        )
        if existing is not None:
            raise ConflictError(
                f"A rig owner named '{existing.name}' already exists "
                f"(code {existing.code})."
            )
        owner.name = name

    if "code" in data and data["code"] is not None:
        code = data["code"].strip()
        if code:
            if _duplicate_code(
                db, RigOwner, code, current_id=owner.id
            ) is not None:
                raise ConflictError(f"Rig owner code '{code}' already exists.")
            owner.code = code

    if "country_id" in data:
        _require_country(db, data["country_id"])
        owner.country_id = data["country_id"]

    if "is_active" in data and data["is_active"] is not None:
        owner.is_active = data["is_active"]

    _apply_verification(owner, data)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Rig owner conflicts with an existing record.") from exc
    return owner


# ---------------------------------------------------------------------------
# Customers / operators
# ---------------------------------------------------------------------------


def list_customers(
    db: Session, *, q: str | None = None, country_id: int | None = None
) -> list[Customer]:
    stmt = select(Customer)
    if country_id:
        stmt = stmt.where(Customer.country_id == country_id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Customer.name.ilike(like), Customer.code.ilike(like))
        )
    return list(db.scalars(stmt.order_by(Customer.name)).all())


def create_customer(db: Session, payload: CustomerCreate) -> Customer:
    _require_country(db, payload.country_id)
    name = payload.name.strip()
    existing = _duplicate_name(db, Customer, name)
    if existing is not None:
        raise ConflictError(
            f"A customer/operator named '{existing.name}' already exists "
            f"(code {existing.code})."
        )
    code = (payload.code or "").strip() or _slug(
        db, Customer, name, max_length=32
    )
    if _duplicate_code(db, Customer, code) is not None:
        raise ConflictError(f"Customer code '{code}' already exists.")
    customer = Customer(
        code=code,
        name=name,
        country_id=payload.country_id,
        is_active=payload.is_active,
        **_verification_values(payload),
    )
    db.add(customer)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Customer conflicts with an existing record.") from exc
    return customer


def get_customer(db: Session, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise NotFoundError("Customer not found")
    return customer


def update_customer(
    db: Session, customer_id: int, payload: CustomerUpdate
) -> Customer:
    customer = get_customer(db, customer_id)
    data = payload.model_dump(exclude_unset=True)
    _validate_verification_update(customer, data)

    if "name" in data:
        name = (data["name"] or "").strip()
        if not name:
            raise ValidationError("Customer name is required")
        existing = _duplicate_name(
            db, Customer, name, current_id=customer.id
        )
        if existing is not None:
            raise ConflictError(
                f"A customer/operator named '{existing.name}' already exists "
                f"(code {existing.code})."
            )
        customer.name = name

    if "code" in data and data["code"] is not None:
        code = data["code"].strip()
        if code:
            if _duplicate_code(
                db, Customer, code, current_id=customer.id
            ) is not None:
                raise ConflictError(f"Customer code '{code}' already exists.")
            customer.code = code

    if "country_id" in data:
        if data["country_id"] is None:
            raise ValidationError("Country is required")
        _require_country(db, data["country_id"])
        if data["country_id"] != customer.country_id:
            if _customer_has_references(db, customer.id):
                raise ConflictError(
                    "This customer/operator has linked rigs, projects or "
                    "activities. Its country cannot be changed; deactivate it "
                    "instead."
                )
            customer.country_id = data["country_id"]

    if "is_active" in data and data["is_active"] is not None:
        customer.is_active = data["is_active"]

    _apply_verification(customer, data)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Customer conflicts with an existing record.") from exc
    return customer


# ---------------------------------------------------------------------------
# Rigs
# ---------------------------------------------------------------------------


def list_rigs(
    db: Session,
    *,
    q: str | None = None,
    country_id: int | None = None,
    customer_id: int | None = None,
    rig_owner_id: int | None = None,
) -> list[Rig]:
    stmt = select(Rig).options(selectinload(Rig.rig_owner), selectinload(Rig.customer))
    if country_id:
        stmt = stmt.where(Rig.country_id == country_id)
    if customer_id:
        stmt = stmt.where(Rig.customer_id == customer_id)
    if rig_owner_id:
        stmt = stmt.where(Rig.rig_owner_id == rig_owner_id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Rig.name.ilike(like),
                Rig.code.ilike(like),
                Rig.contractor.ilike(like),
                Rig.rig_type.ilike(like),
                Rig.rig_owner.has(RigOwner.name.ilike(like)),
                Rig.customer.has(Customer.name.ilike(like)),
            )
        )
    return list(db.scalars(stmt.order_by(Rig.name)).all())


def create_rig(db: Session, payload: RigCreate) -> Rig:
    _require_country(db, payload.country_id)
    customer = _require_customer(db, payload.customer_id)
    _require_owner(db, payload.rig_owner_id)
    if customer is not None and customer.country_id != payload.country_id:
        raise ValidationError(
            "Customer does not belong to the selected rig country"
        )

    name = payload.name.strip()
    existing = db.scalar(
        select(Rig).where(
            Rig.name.ilike(name),
            Rig.country_id == payload.country_id,
        )
    )
    if existing is not None:
        raise ConflictError(
            f"A rig named '{existing.name}' already exists in this country "
            f"(code {existing.code})."
        )
    code = (payload.code or "").strip() or _slug(
        db, Rig, name, max_length=48
    )
    if _duplicate_code(db, Rig, code) is not None:
        raise ConflictError(f"Rig code '{code}' already exists.")

    rig = Rig(
        code=code,
        name=name,
        country_id=payload.country_id,
        customer_id=payload.customer_id,
        rig_owner_id=payload.rig_owner_id,
        contractor=_clean(payload.contractor),
        rig_type=_clean(payload.rig_type),
        location=_clean(payload.location),
        water_depth_ft=payload.water_depth_ft,
        is_active=payload.is_active,
        **_verification_values(payload),
    )
    db.add(rig)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Rig conflicts with an existing record.") from exc
    return get_rig(db, rig.id)


def get_rig(db: Session, rig_id: int) -> Rig:
    rig = db.scalar(
        select(Rig)
        .options(selectinload(Rig.rig_owner))
        .where(Rig.id == rig_id)
    )
    if rig is None:
        raise NotFoundError("Rig not found")
    return rig


def update_rig(db: Session, rig_id: int, payload: RigUpdate) -> Rig:
    rig = get_rig(db, rig_id)
    data = payload.model_dump(exclude_unset=True)
    _validate_verification_update(rig, data)

    new_country_id = data.get("country_id", rig.country_id)
    if new_country_id is None:
        raise ValidationError("Country is required")
    _require_country(db, new_country_id)

    new_customer_id = data.get("customer_id", rig.customer_id)
    customer = _require_customer(db, new_customer_id)
    if customer is not None and customer.country_id != new_country_id:
        raise ValidationError(
            "Customer does not belong to the selected rig country"
        )

    new_owner_id = data.get("rig_owner_id", rig.rig_owner_id)
    _require_owner(db, new_owner_id)

    if (
        new_country_id != rig.country_id
        or new_customer_id != rig.customer_id
    ) and _rig_has_references(db, rig.id):
        raise ConflictError(
            "This rig has linked projects or activities. Its country and "
            "customer cannot be changed; deactivate it instead."
        )

    if "name" in data:
        name = (data["name"] or "").strip()
        if not name:
            raise ValidationError("Rig name is required")
        existing = db.scalar(
            select(Rig).where(
                Rig.name.ilike(name),
                Rig.country_id == new_country_id,
                Rig.id != rig.id,
            )
        )
        if existing is not None:
            raise ConflictError(
                f"A rig named '{existing.name}' already exists in this country "
                f"(code {existing.code})."
            )
        rig.name = name

    if "code" in data and data["code"] is not None:
        code = data["code"].strip()
        if code:
            if _duplicate_code(db, Rig, code, current_id=rig.id) is not None:
                raise ConflictError(f"Rig code '{code}' already exists.")
            rig.code = code

    rig.country_id = new_country_id
    rig.customer_id = new_customer_id
    rig.rig_owner_id = new_owner_id
    for field in ("contractor", "rig_type", "location"):
        if field in data:
            setattr(rig, field, _clean(data[field]))
    if "water_depth_ft" in data:
        rig.water_depth_ft = data["water_depth_ft"]
    if "is_active" in data and data["is_active"] is not None:
        rig.is_active = data["is_active"]
    _apply_verification(rig, data)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Rig conflicts with an existing record.") from exc
    return get_rig(db, rig.id)


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


def list_projects(
    db: Session,
    *,
    q: str | None = None,
    rig_id: int | None = None,
    customer_id: int | None = None,
) -> list[Project]:
    stmt = select(Project)
    if rig_id:
        stmt = stmt.where(Project.rig_id == rig_id)
    if customer_id:
        stmt = stmt.where(Project.customer_id == customer_id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Project.name.ilike(like), Project.code.ilike(like))
        )
    return list(db.scalars(stmt.order_by(Project.name)).all())


def get_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found")
    return project


def create_project(db: Session, payload: ProjectCreate) -> Project:
    rig, _ = _validate_project_links(db, payload.rig_id, payload.customer_id)

    name = payload.name.strip()
    existing = _duplicate_name(db, Project, name)
    if existing is not None:
        raise ConflictError(
            f"A project named '{existing.name}' already exists "
            f"(code {existing.code})."
        )
    code = (payload.code or "").strip() or _slug(
        db, Project, name, max_length=48
    )
    if _duplicate_code(db, Project, code) is not None:
        raise ConflictError(f"Project code '{code}' already exists.")

    project = Project(
        code=code,
        name=name,
        rig_id=rig.id,
        customer_id=payload.customer_id,
        description=_clean(payload.description),
        is_active=payload.is_active,
    )
    db.add(project)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Project conflicts with an existing record.") from exc
    return project


def update_project(
    db: Session, project_id: int, payload: ProjectUpdate
) -> Project:
    project = _require_project(db, project_id)
    data = payload.model_dump(exclude_unset=True)

    new_rig_id = data.get("rig_id", project.rig_id)
    new_customer_id = data.get("customer_id", project.customer_id)
    if new_customer_id is None:
        raise ValidationError("Customer is required")
    rig, _ = _validate_project_links(db, new_rig_id, new_customer_id)

    structural_change = (
        new_rig_id != project.rig_id
        or new_customer_id != project.customer_id
    )
    if structural_change and _project_has_activities(db, project.id):
        raise ConflictError(
            "This project has activity windows. Its rig and customer cannot be "
            "changed; deactivate it instead."
        )

    if "name" in data:
        name = (data["name"] or "").strip()
        if not name:
            raise ValidationError("Project name is required")
        existing = _duplicate_name(
            db, Project, name, current_id=project.id
        )
        if existing is not None:
            raise ConflictError(
                f"A project named '{existing.name}' already exists "
                f"(code {existing.code})."
            )
        project.name = name

    if "code" in data and data["code"] is not None:
        code = data["code"].strip()
        if code:
            if _duplicate_code(
                db, Project, code, current_id=project.id
            ) is not None:
                raise ConflictError(f"Project code '{code}' already exists.")
            project.code = code

    project.rig_id = rig.id
    project.customer_id = new_customer_id
    if "description" in data:
        project.description = _clean(data["description"])
    if "is_active" in data and data["is_active"] is not None:
        project.is_active = data["is_active"]

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Project conflicts with an existing record.") from exc
    return project


# ---------------------------------------------------------------------------
# Service types
# ---------------------------------------------------------------------------


def list_service_types(db: Session) -> list[ServiceType]:
    return list(
        db.scalars(
            select(ServiceType).order_by(ServiceType.sort_order, ServiceType.name)
        ).all()
    )


def create_service_type(db: Session, payload: ServiceTypeCreate) -> ServiceType:
    name = payload.name.strip()
    existing = _duplicate_name(db, ServiceType, name)
    if existing is not None:
        raise ConflictError(
            f"A service type named '{existing.name}' already exists "
            f"(code {existing.code})."
        )
    code = (payload.code or "").strip() or _slug(
        db, ServiceType, name, max_length=32
    )
    if db.scalar(select(ServiceType).where(ServiceType.code == code)) is not None:
        raise ConflictError(f"Service type code '{code}' already exists.")
    service_type = ServiceType(
        code=code,
        name=name,
        group=payload.group,
        description=_clean(payload.description),
        sort_order=payload.sort_order,
        is_active=payload.is_active,
        source_url=_clean(payload.source_url),
        verification_status=payload.verification_status,
        last_verified_at=payload.last_verified_at,
    )
    db.add(service_type)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "Service type conflicts with an existing record."
        ) from exc
    return service_type
