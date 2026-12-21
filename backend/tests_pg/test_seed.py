"""Seed population and idempotency on a real PostgreSQL database."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    ActivityWindow,
    Country,
    Customer,
    Project,
    Region,
    Rig,
    RigOwner,
    ServiceCompany,
    ServiceType,
    SourceSystem,
)
from app.services.seed import seed_if_empty, seed_master_data

SEEDED_MODELS = (
    Region,
    Country,
    Customer,
    RigOwner,
    Rig,
    Project,
    ActivityWindow,
    ServiceCompany,
    ServiceType,
    SourceSystem,
)

EXPECTED_SEED_COUNTS = {
    "regions": 7,
    "countries": 25,
    "customers": 61,
    "rig_owners": 30,
    "rigs": 57,
    "projects": 7,
    "activity_windows": 16,
    "service_companies": 10,
    "service_types": 11,
    "source_systems": 4,
}


def _counts(db: Session) -> dict[str, int]:
    return {
        model.__tablename__: db.scalar(
            select(func.count()).select_from(model)
        )
        for model in SEEDED_MODELS
    }


def test_seed_populates_empty_database_and_is_idempotent(db: Session) -> None:
    assert db.scalar(select(func.count()).select_from(Region)) == 0

    assert seed_if_empty(db) is True
    db.commit()
    assert _counts(db) == EXPECTED_SEED_COUNTS

    assert seed_if_empty(db) is False
    assert seed_master_data(db) is False
    db.commit()
    assert _counts(db) == EXPECTED_SEED_COUNTS


def test_seed_master_data_preserves_user_edits(seeded_db: Session) -> None:
    company = seeded_db.scalar(
        select(ServiceCompany).where(ServiceCompany.code == "SLB")
    )
    assert company is not None
    company.notes = "Founder edit kept by the integration test"
    company.website = "https://founder.example/slb"
    seeded_db.commit()

    assert seed_master_data(seeded_db) is False
    seeded_db.expire_all()

    reloaded = seeded_db.scalar(
        select(ServiceCompany).where(ServiceCompany.code == "SLB")
    )
    assert reloaded is not None
    assert reloaded.notes == "Founder edit kept by the integration test"
    assert reloaded.website == "https://founder.example/slb"
