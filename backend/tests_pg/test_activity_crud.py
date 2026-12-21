"""Activity CRUD, persistence, timezone round-trip and relationship cascades."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.enums import ActivityStatus, SyncStatus
from app.models import (
    ActivityFieldOverride,
    ActivityWindow,
    activity_service_companies,
    activity_service_types,
)
from app.schemas import ActivityUpdate
from app.services.activities import (
    delete_activity,
    get_activity,
    update_activity,
)
from tests_pg.factories import create_sample_activity


def test_create_read_update_delete_round_trip(seeded_db: Session) -> None:
    created = create_sample_activity(seeded_db)
    activity_id = created.id
    gad_id = created.gad_activity_id
    assert gad_id.startswith("GAD-")
    assert created.title == "PostgreSQL integration activity"
    assert created.status == ActivityStatus.PLANNED
    assert created.sync_status == SyncStatus.MANUAL
    assert created.region_id == created.country.region_id

    seeded_db.expire_all()
    reloaded = get_activity(seeded_db, activity_id)
    assert reloaded.gad_activity_id == gad_id
    assert reloaded.title == "PostgreSQL integration activity"
    assert reloaded.notes == "Created by the PostgreSQL integration suite"

    updated = update_activity(
        seeded_db,
        activity_id,
        ActivityUpdate(
            title="Updated PostgreSQL activity",
            status=ActivityStatus.CONFIRMED,
            notes="Updated in the integration suite",
        ),
    )
    assert updated.title == "Updated PostgreSQL activity"
    assert updated.status == ActivityStatus.CONFIRMED

    seeded_db.expire_all()
    reloaded = get_activity(seeded_db, activity_id)
    assert reloaded.title == "Updated PostgreSQL activity"
    assert reloaded.status == ActivityStatus.CONFIRMED
    assert reloaded.notes == "Updated in the integration suite"

    delete_activity(seeded_db, activity_id)
    seeded_db.expire_all()
    remaining = seeded_db.scalar(
        select(func.count())
        .select_from(ActivityWindow)
        .where(ActivityWindow.id == activity_id)
    )
    assert remaining == 0


def test_timezone_aware_datetime_round_trip(seeded_db: Session) -> None:
    observed = datetime(2026, 3, 1, 8, 30, 15, 123456, tzinfo=timezone.utc)
    synced = datetime(
        2026, 3, 1, 9, 0, tzinfo=timezone(timedelta(hours=10))
    )
    created = create_sample_activity(
        seeded_db,
        source_observed_at=observed,
        last_synced_at=synced,
    )
    activity_id = created.id

    seeded_db.expire_all()
    reloaded = get_activity(seeded_db, activity_id)
    assert reloaded.source_observed_at == observed
    assert reloaded.source_observed_at.tzinfo is not None
    assert reloaded.source_observed_at.utcoffset() == timedelta(0)
    assert reloaded.last_synced_at == synced
    assert reloaded.last_synced_at.tzinfo is not None


def test_delete_activity_cascades_overrides_and_associations(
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

    assert (
        seeded_db.scalar(
            select(func.count())
            .select_from(ActivityFieldOverride)
            .where(ActivityFieldOverride.activity_id == activity_id)
        )
        == 1
    )
    assert (
        seeded_db.scalar(
            select(func.count())
            .select_from(activity_service_types)
            .where(activity_service_types.c.activity_id == activity_id)
        )
        >= 1
    )
    assert (
        seeded_db.scalar(
            select(func.count())
            .select_from(activity_service_companies)
            .where(activity_service_companies.c.activity_id == activity_id)
        )
        >= 1
    )

    delete_activity(seeded_db, activity_id)
    seeded_db.expire_all()

    assert seeded_db.get(ActivityWindow, activity_id) is None
    assert (
        seeded_db.scalar(
            select(func.count())
            .select_from(ActivityFieldOverride)
            .where(ActivityFieldOverride.activity_id == activity_id)
        )
        == 0
    )
    assert (
        seeded_db.scalar(
            select(func.count())
            .select_from(activity_service_types)
            .where(activity_service_types.c.activity_id == activity_id)
        )
        == 0
    )
    assert (
        seeded_db.scalar(
            select(func.count())
            .select_from(activity_service_companies)
            .where(activity_service_companies.c.activity_id == activity_id)
        )
        == 0
    )
