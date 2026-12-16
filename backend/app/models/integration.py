"""Integration sources and the incoming activity queue.

Phase 1 only prepares the structures/endpoints. No ADI call is made. A future
worker will read queue items, resolve conflicts against field overrides, and
apply changes; removals from a source must never delete a GADA activity.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, relationship, mapped_column

from app.enums import ChangeType, QueueStatus, SourceKind
from app.models.base import Base, TimestampMixin, utcnow

if TYPE_CHECKING:
    from app.models.activities import ActivityWindow


class SourceSystem(Base, TimestampMixin):
    __tablename__ = "source_systems"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(48), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    kind: Mapped[SourceKind] = mapped_column(
        SAEnum(SourceKind, native_enum=False, length=24, create_constraint=False),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    base_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    auth_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Non-secret integration settings only. Credentials live in environment /
    # secret storage, never in the database.
    config: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    activities: Mapped[list[ActivityWindow]] = relationship(
        back_populates="source_system"
    )
    incoming_items: Mapped[list[IncomingActivity]] = relationship(
        back_populates="source_system"
    )


class IncomingActivity(Base):
    __tablename__ = "incoming_activities"
    __table_args__ = (
        Index("ix_incoming_status_received", "status", "received_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_system_id: Mapped[int] = mapped_column(
        ForeignKey("source_systems.id", ondelete="RESTRICT"), index=True
    )
    external_source_id: Mapped[str] = mapped_column(String(160), index=True)
    event_type: Mapped[ChangeType] = mapped_column(
        SAEnum(ChangeType, native_enum=False, length=16, create_constraint=False),
        default=ChangeType.UPSERT,
        nullable=False,
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    source_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    external_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    status: Mapped[QueueStatus] = mapped_column(
        SAEnum(QueueStatus, native_enum=False, length=16, create_constraint=False),
        default=QueueStatus.PENDING,
        nullable=False,
        index=True,
    )
    duplicate_detected: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    duplicate_of_activity_id: Mapped[int | None] = mapped_column(
        ForeignKey("activity_windows.id", ondelete="SET NULL"), nullable=True
    )
    applied_activity_id: Mapped[int | None] = mapped_column(
        ForeignKey("activity_windows.id", ondelete="SET NULL"), nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    source_system: Mapped[SourceSystem] = relationship(
        back_populates="incoming_items"
    )
    duplicate_of_activity: Mapped[ActivityWindow | None] = relationship(
        foreign_keys=[duplicate_of_activity_id]
    )
    applied_activity: Mapped[ActivityWindow | None] = relationship(
        foreign_keys=[applied_activity_id]
    )
