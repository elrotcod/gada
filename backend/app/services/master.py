"""Master directory CRUD with duplicate prevention.

The directories are deliberately append-friendly: a missing rig, customer or
owner can be added from the New Activity workflow, but an existing name or code
is rejected instead of silently creating a second record. Verification fields
are carried through unchanged so an UNVERIFIED quick-add never masquerades as a
verified record.
"""

from __future__ import annotations

import re

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import Country, Customer, Rig, RigOwner
from app.models.companies import ServiceType
from app.schemas import (
    CustomerCreate,
    RigCreate,
    RigOwnerCreate,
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
    if db.scalar(select(Customer).where(Customer.code == code)) is not None:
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
    if db.scalar(select(Rig).where(Rig.code == code)) is not None:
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
    return rig


def get_rig(db: Session, rig_id: int) -> Rig:
    rig = db.get(Rig, rig_id)
    if rig is None:
        raise NotFoundError("Rig not found")
    return rig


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
