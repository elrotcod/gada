"""Deterministic rows for PostgreSQL integration tests."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import ActivityStatus, SyncStatus
from app.models import (
    ActivityWindow,
    Rig,
    ServiceCompany,
    ServiceType,
    SourceSystem,
)
from app.schemas import ActivityCreate
from app.services.activities import create_activity


def pick_activity_dimensions(db: Session) -> dict:
    rig = db.scalar(
        select(Rig).where(Rig.customer_id.isnot(None)).order_by(Rig.id)
    )
    if rig is None:
        raise AssertionError("Seed data has no assigned rig")
    company = db.scalar(select(ServiceCompany).order_by(ServiceCompany.id))
    service_type = db.scalar(select(ServiceType).order_by(ServiceType.id))
    source = db.scalar(
        select(SourceSystem).where(SourceSystem.code == "MANUAL")
    )
    if company is None or service_type is None or source is None:
        raise AssertionError("Seed data is missing reference records")
    return {
        "rig": rig,
        "company": company,
        "service_type": service_type,
        "source": source,
    }


def activity_create_payload(db: Session, **overrides) -> ActivityCreate:
    dims = pick_activity_dimensions(db)
    rig = dims["rig"]
    values = dict(
        title="PostgreSQL integration activity",
        region_id=rig.country.region_id,
        country_id=rig.country_id,
        customer_id=rig.customer_id,
        rig_id=rig.id,
        service_company_id=dims["company"].id,
        service_type_ids=[dims["service_type"].id],
        start_date=date(2026, 2, 2),
        end_date=date(2026, 2, 6),
        status=ActivityStatus.PLANNED,
        notes="Created by the PostgreSQL integration suite",
        source_observed_at=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc),
    )
    values.update(overrides)
    return ActivityCreate(**values)


def create_sample_activity(db: Session, **overrides) -> ActivityWindow:
    return create_activity(db, activity_create_payload(db, **overrides))


def activity_row(db: Session, **overrides) -> ActivityWindow:
    """Build an unsaved ORM row without service-level validation."""

    dims = pick_activity_dimensions(db)
    rig = dims["rig"]
    values = dict(
        gad_activity_id=f"GAD-TEST-{uuid.uuid4().hex[:10].upper()}",
        title="Constraint probe activity",
        region_id=rig.country.region_id,
        country_id=rig.country_id,
        customer_id=rig.customer_id,
        rig_id=rig.id,
        project_id=None,
        service_company_id=dims["company"].id,
        start_date=date(2026, 2, 2),
        end_date=date(2026, 2, 6),
        status=ActivityStatus.PLANNED,
        source_system_id=dims["source"].id,
        sync_status=SyncStatus.MANUAL,
        is_manually_verified=False,
    )
    values.update(overrides)
    return ActivityWindow(**values)
