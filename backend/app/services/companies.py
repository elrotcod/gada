"""Service company directory management."""

from __future__ import annotations

import re

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import ActivityWindow, ServiceCompany
from app.models.companies import ServiceType
from app.schemas import CompanyCreate, CompanyUpdate, ServiceCompanyRead
from app.services.errors import ConflictError, NotFoundError, ValidationError
from app.services.reference import _company_read, company_activity_counts


def _slug_code(db: Session, name: str, current_id: int | None = None) -> str:
    base = re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")[:40] or "COMPANY"
    candidate = base
    suffix = 2
    while True:
        stmt = select(ServiceCompany).where(ServiceCompany.code == candidate)
        if current_id:
            stmt = stmt.where(ServiceCompany.id != current_id)
        if db.scalar(stmt) is None:
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


def _get_company(db: Session, company_id: int) -> ServiceCompany:
    company = db.scalar(
        select(ServiceCompany)
        .options(selectinload(ServiceCompany.service_types))
        .where(ServiceCompany.id == company_id)
    )
    if company is None:
        raise NotFoundError("Service company not found")
    return company


def _resolve_service_types(
    db: Session, service_type_ids: list[int]
) -> list[ServiceType]:
    ids = sorted(set(service_type_ids))
    if not ids:
        return []
    types = list(
        db.scalars(select(ServiceType).where(ServiceType.id.in_(ids))).all()
    )
    if len(types) != len(ids):
        raise ValidationError("One or more service types do not exist")
    return sorted(types, key=lambda item: (item.sort_order, item.code))


def create_company(db: Session, payload: CompanyCreate) -> ServiceCompanyRead:
    name = payload.name.strip()
    if not name:
        raise ValidationError("Company name is required")
    if db.scalar(select(ServiceCompany).where(func.lower(ServiceCompany.name) == name.lower())):
        raise ConflictError("A company with this name already exists")

    code = (payload.code or "").strip().upper() or _slug_code(db, name)
    if db.scalar(select(ServiceCompany).where(ServiceCompany.code == code)):
        raise ConflictError(f"Company code '{code}' already exists")

    service_types = _resolve_service_types(db, payload.service_type_ids)
    if not service_types:
        raise ValidationError("Select at least one service type for the company")

    max_order = db.scalar(select(func.max(ServiceCompany.sort_order))) or 0
    company = ServiceCompany(
        name=name,
        code=code,
        color=payload.color,
        accent_color=payload.accent_color,
        text_color=payload.text_color,
        service_types=service_types,
        is_active=payload.is_active,
        sort_order=payload.sort_order if payload.sort_order != 100 else max_order + 10,
    )
    db.add(company)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Company name or code already exists") from exc
    return _company_read(_get_company(db, company.id), 0)


def update_company(
    db: Session, company_id: int, payload: CompanyUpdate
) -> ServiceCompanyRead:
    company = _get_company(db, company_id)
    data = payload.model_dump(exclude_unset=True)

    if "name" in data:
        name = (data["name"] or "").strip()
        if not name:
            raise ValidationError("Company name is required")
        duplicate = db.scalar(
            select(ServiceCompany).where(
                func.lower(ServiceCompany.name) == name.lower(),
                ServiceCompany.id != company.id,
            )
        )
        if duplicate:
            raise ConflictError("A company with this name already exists")
        company.name = name

    if "code" in data and data["code"]:
        code = data["code"].strip().upper()
        duplicate = db.scalar(
            select(ServiceCompany).where(
                ServiceCompany.code == code,
                ServiceCompany.id != company.id,
            )
        )
        if duplicate:
            raise ConflictError(f"Company code '{code}' already exists")
        company.code = code

    for field in ("color", "accent_color", "text_color", "is_active", "sort_order"):
        if field in data and data[field] is not None:
            setattr(company, field, data[field])

    if "service_type_ids" in data and data["service_type_ids"] is not None:
        company.service_types = _resolve_service_types(
            db, data["service_type_ids"]
        )
        if not company.service_types:
            raise ValidationError("Select at least one service type for the company")

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Company name or code already exists") from exc

    counts = company_activity_counts(db)
    return _company_read(_get_company(db, company.id), counts.get(company.id, 0))


def delete_company(db: Session, company_id: int) -> None:
    company = _get_company(db, company_id)
    activity_count = db.scalar(
        select(func.count(ActivityWindow.id)).where(
            or_(
                ActivityWindow.service_company_id == company.id,
                ActivityWindow.service_companies.any(
                    ServiceCompany.id == company.id
                ),
            )
        )
    )
    if activity_count:
        raise ConflictError(
            "This company has activity windows. Deactivate it instead of deleting."
        )
    db.delete(company)
    db.commit()
