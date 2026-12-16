"""Incoming activity queue primitives.

No outbound ADI calls are made in Phase 1. This module only records and
de-duplicates candidate changes so the future synchronisation worker has a
stable contract to build on.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.enums import QueueStatus, SourceKind
from app.models import ActivityWindow, IncomingActivity, SourceSystem
from app.schemas import IncomingActivityCreate
from app.services.errors import NotFoundError, ValidationError


def get_source_by_code(db: Session, code: str) -> SourceSystem:
    source = db.scalar(
        select(SourceSystem).where(SourceSystem.code == code.strip().upper())
    )
    if source is None:
        raise NotFoundError(f"Unknown source system '{code}'")
    return source


def list_sources(db: Session) -> list[SourceSystem]:
    return list(db.scalars(select(SourceSystem).order_by(SourceSystem.id)).all())


def list_incoming(
    db: Session,
    *,
    status: QueueStatus | None = None,
    limit: int = 200,
) -> list[IncomingActivity]:
    stmt = (
        select(IncomingActivity)
        .options(selectinload(IncomingActivity.source_system))
        .order_by(IncomingActivity.received_at.desc(), IncomingActivity.id.desc())
        .limit(min(max(limit, 1), 1000))
    )
    if status:
        stmt = stmt.where(IncomingActivity.status == status)
    return list(db.scalars(stmt).all())


def create_incoming(
    db: Session, payload: IncomingActivityCreate
) -> IncomingActivity:
    source = get_source_by_code(db, payload.source_system_code)
    if source.kind == SourceKind.MANUAL:
        raise ValidationError(
            "Incoming queue items must come from a non-manual source system"
        )

    # Idempotency: an identical pending event is returned instead of queued twice.
    existing_event = db.scalar(
        select(IncomingActivity)
        .options(selectinload(IncomingActivity.source_system))
        .where(
            IncomingActivity.source_system_id == source.id,
            IncomingActivity.external_source_id == payload.external_source_id,
            IncomingActivity.status == QueueStatus.PENDING,
            IncomingActivity.source_version == payload.source_version,
        )
        .order_by(IncomingActivity.id.desc())
    )
    if existing_event is not None and existing_event.payload == payload.payload:
        return existing_event

    # Source System + External Source ID is the GADA-wide idempotency key.
    # An existing activity is flagged and linked; it must be updated, never
    # inserted a second time. Removals never delete it.
    existing_activity = db.scalar(
        select(ActivityWindow).where(
            ActivityWindow.source_system_id == source.id,
            ActivityWindow.external_source_id == payload.external_source_id,
        )
    )

    item = IncomingActivity(
        source_system_id=source.id,
        external_source_id=payload.external_source_id,
        event_type=payload.event_type,
        payload=payload.payload,
        source_version=payload.source_version,
        source_url=payload.source_url,
        external_updated_at=payload.external_updated_at,
        status=QueueStatus.PENDING,
        duplicate_detected=existing_activity is not None,
        duplicate_of_activity_id=existing_activity.id if existing_activity else None,
    )
    db.add(item)
    db.commit()
    return db.scalar(
        select(IncomingActivity)
        .options(selectinload(IncomingActivity.source_system))
        .where(IncomingActivity.id == item.id)
    )
