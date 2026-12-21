"""Foreign-key, uniqueness, check, restrict and cascade behaviour on PostgreSQL.

The SQLite suite does not enable ``PRAGMA foreign_keys=ON``, so these
constraints are only exercised by this PostgreSQL suite.
"""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.enums import ActivityStatus, SyncStatus
from app.models import (
    ActivityFieldOverride,
    ActivityWindow,
    Country,
    Customer,
    IncomingActivity,
    Rig,
    SourceSystem,
    activity_service_companies,
    activity_service_types,
)
from tests_pg.factories import activity_row, create_sample_activity


def test_foreign_key_rejects_unknown_country(db: Session) -> None:
    db.add(
        Rig(
            code=f"TEST-FK-{uuid.uuid4().hex[:8].upper()}",
            name="FK probe rig",
            country_id=999_999_999,
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_restrict_prevents_deleting_referenced_country(
    seeded_db: Session,
) -> None:
    country_id = seeded_db.scalar(select(Country.id).where(Country.code == "AU"))
    assert country_id is not None
    with pytest.raises(IntegrityError):
        seeded_db.execute(
            text("DELETE FROM countries WHERE id = :id"), {"id": country_id}
        )
        seeded_db.commit()
    seeded_db.rollback()


def test_unique_rig_code_is_enforced(seeded_db: Session) -> None:
    existing = seeded_db.scalar(select(Rig).order_by(Rig.id))
    assert existing is not None
    seeded_db.add(
        Rig(
            code=existing.code,
            name="Duplicate code rig",
            country_id=existing.country_id,
        )
    )
    with pytest.raises(IntegrityError):
        seeded_db.commit()
    seeded_db.rollback()


def test_unique_customer_name_is_enforced(seeded_db: Session) -> None:
    existing = seeded_db.scalar(select(Customer).order_by(Customer.id))
    assert existing is not None
    seeded_db.add(
        Customer(
            code=f"TEST-{uuid.uuid4().hex[:8].upper()}",
            name=existing.name,
            country_id=existing.country_id,
        )
    )
    with pytest.raises(IntegrityError):
        seeded_db.commit()
    seeded_db.rollback()


def test_unique_gad_activity_id_is_enforced(seeded_db: Session) -> None:
    existing = seeded_db.scalar(select(ActivityWindow).order_by(ActivityWindow.id))
    assert existing is not None
    seeded_db.add(
        activity_row(seeded_db, gad_activity_id=existing.gad_activity_id)
    )
    with pytest.raises(IntegrityError):
        seeded_db.commit()
    seeded_db.rollback()


def test_unique_source_system_external_id_pair_is_enforced(
    seeded_db: Session,
) -> None:
    existing = seeded_db.scalar(
        select(ActivityWindow).where(ActivityWindow.external_source_id.isnot(None))
    )
    assert existing is not None
    seeded_db.add(
        activity_row(
            seeded_db,
            source_system_id=existing.source_system_id,
            external_source_id=existing.external_source_id,
        )
    )
    with pytest.raises(IntegrityError):
        seeded_db.commit()
    seeded_db.rollback()


def test_check_constraint_rejects_end_before_start(seeded_db: Session) -> None:
    seeded_db.add(
        activity_row(
            seeded_db,
            start_date=date(2026, 3, 10),
            end_date=date(2026, 3, 1),
            status=ActivityStatus.PLANNED,
            sync_status=SyncStatus.MANUAL,
        )
    )
    with pytest.raises(IntegrityError):
        seeded_db.commit()
    seeded_db.rollback()


def test_deleting_activity_cascades_overrides_and_associations(
    seeded_db: Session,
) -> None:
    activity = create_sample_activity(seeded_db)
    activity_id = activity.id
    seeded_db.add(
        ActivityFieldOverride(
            activity_id=activity_id,
            field_name="notes",
            source_value="source",
            override_value="local override",
        )
    )
    seeded_db.commit()

    def count(model, column) -> int:
        return seeded_db.scalar(
            select(func.count()).select_from(model).where(column == activity_id)
        )

    assert count(ActivityFieldOverride, ActivityFieldOverride.activity_id) == 1
    assert (
        count(
            activity_service_types,
            activity_service_types.c.activity_id,
        )
        >= 1
    )
    assert (
        count(
            activity_service_companies,
            activity_service_companies.c.activity_id,
        )
        >= 1
    )

    seeded_db.execute(
        text("DELETE FROM activity_windows WHERE id = :id"), {"id": activity_id}
    )
    seeded_db.commit()
    seeded_db.expire_all()

    assert seeded_db.get(ActivityWindow, activity_id) is None
    assert count(ActivityFieldOverride, ActivityFieldOverride.activity_id) == 0
    assert (
        count(
            activity_service_types,
            activity_service_types.c.activity_id,
        )
        == 0
    )
    assert (
        count(
            activity_service_companies,
            activity_service_companies.c.activity_id,
        )
        == 0
    )


def test_restrict_prevents_deleting_referenced_service_company(
    seeded_db: Session,
) -> None:
    activity = create_sample_activity(seeded_db)
    company_id = activity.service_company_id
    with pytest.raises(IntegrityError):
        seeded_db.execute(
            text("DELETE FROM service_companies WHERE id = :id"),
            {"id": company_id},
        )
        seeded_db.commit()
    seeded_db.rollback()


def test_incoming_activity_link_is_set_null_on_activity_delete(
    seeded_db: Session,
) -> None:
    activity = create_sample_activity(seeded_db)
    activity_id = activity.id
    source = seeded_db.scalar(
        select(SourceSystem).where(SourceSystem.code == "ADI")
    )
    assert source is not None
    incoming = IncomingActivity(
        source_system_id=source.id,
        external_source_id=f"TEST-{uuid.uuid4().hex[:8]}",
        payload={"probe": True},
        applied_activity_id=activity_id,
    )
    seeded_db.add(incoming)
    seeded_db.commit()
    incoming_id = incoming.id

    seeded_db.execute(
        text("DELETE FROM activity_windows WHERE id = :id"), {"id": activity_id}
    )
    seeded_db.commit()
    seeded_db.expire_all()

    reloaded = seeded_db.get(IncomingActivity, incoming_id)
    assert reloaded is not None
    assert reloaded.applied_activity_id is None
