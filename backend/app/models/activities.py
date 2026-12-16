"""Activity windows and field-level source override tracking."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, relationship, mapped_column

from app.enums import ActivityStatus, SyncStatus
from app.models.base import Base, TimestampMixin, utcnow
from app.models.companies import ServiceCompany, ServiceType
from app.models.hierarchy import Country, Customer, Project, Region, Rig

activity_service_types = Table(
    "activity_service_types",
    Base.metadata,
    Column(
        "activity_id",
        ForeignKey("activity_windows.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "service_type_id",
        ForeignKey("service_types.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)

activity_service_companies = Table(
    "activity_service_companies",
    Base.metadata,
    Column(
        "activity_id",
        ForeignKey("activity_windows.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "company_id",
        ForeignKey("service_companies.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)


class ActivityWindow(Base, TimestampMixin):
    """One operational activity window.

    The hierarchy dimensions are stored on the activity (in addition to the
    normalised hierarchy) because activities are the analytical fact table and
    because source systems can report historic dimensions.
    """

    __tablename__ = "activity_windows"
    __table_args__ = (
        UniqueConstraint(
            "source_system_id",
            "external_source_id",
            name="uq_activity_source_external",
        ),
        CheckConstraint("end_date >= start_date", name="ck_activity_date_order"),
        Index("ix_activity_dates", "start_date", "end_date"),
        Index("ix_activity_company_dates", "service_company_id", "start_date"),
        Index("ix_activity_status_dates", "status", "start_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # Stable, user-facing identifier used by integrations and audit trails.
    gad_activity_id: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )

    title: Mapped[str] = mapped_column(String(240), nullable=False)

    region_id: Mapped[int] = mapped_column(
        ForeignKey("regions.id", ondelete="RESTRICT"), index=True
    )
    country_id: Mapped[int] = mapped_column(
        ForeignKey("countries.id", ondelete="RESTRICT"), index=True
    )
    customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), index=True, nullable=True
    )
    rig_id: Mapped[int] = mapped_column(
        ForeignKey("rigs.id", ondelete="RESTRICT"), index=True
    )
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="RESTRICT"), index=True, nullable=True
    )
    service_company_id: Mapped[int] = mapped_column(
        ForeignKey("service_companies.id", ondelete="RESTRICT"), index=True
    )

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)

    status: Mapped[ActivityStatus] = mapped_column(
        SAEnum(
            ActivityStatus,
            native_enum=False,
            length=24,
            create_constraint=False,
        ),
        default=ActivityStatus.PROPOSED,
        nullable=False,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # --- Hybrid source / integration metadata ---------------------------
    source_system_id: Mapped[int] = mapped_column(
        ForeignKey("source_systems.id", ondelete="RESTRICT"), index=True
    )
    external_source_id: Mapped[str | None] = mapped_column(
        String(160), nullable=True, index=True
    )
    source_status: Mapped[str | None] = mapped_column(String(80), nullable=True)
    source_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    source_payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )
    source_observed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source_removed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sync_status: Mapped[SyncStatus] = mapped_column(
        SAEnum(SyncStatus, native_enum=False, length=24, create_constraint=False),
        default=SyncStatus.MANUAL,
        nullable=False,
        index=True,
    )
    is_manually_verified: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    region: Mapped[Region] = relationship()
    country: Mapped[Country] = relationship()
    customer: Mapped[Customer | None] = relationship()
    rig: Mapped[Rig] = relationship()
    project: Mapped[Project | None] = relationship(back_populates="activities")
    service_company: Mapped[ServiceCompany] = relationship(
        back_populates="activities"
    )
    service_companies: Mapped[list[ServiceCompany]] = relationship(
        secondary=activity_service_companies,
        order_by="ServiceCompany.sort_order",
    )
    source_system: Mapped["SourceSystem"] = relationship(  # noqa: F821
        back_populates="activities"
    )
    service_types: Mapped[list[ServiceType]] = relationship(
        secondary=activity_service_types,
        order_by="ServiceType.sort_order",
    )
    field_overrides: Mapped[list[ActivityFieldOverride]] = relationship(
        back_populates="activity",
        cascade="all, delete-orphan",
    )

    @property
    def field_override_count(self) -> int:
        return len(self.field_overrides)


class ActivityFieldOverride(Base):
    """Records locally verified values for fields on sourced activities.

    A future sync worker must consult this table before writing a source value
    and must never overwrite an active override. The source value is retained
    alongside the local value as evidence.
    """

    __tablename__ = "activity_field_overrides"
    __table_args__ = (
        UniqueConstraint("activity_id", "field_name", name="uq_override_field"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    activity_id: Mapped[int] = mapped_column(
        ForeignKey("activity_windows.id", ondelete="CASCADE"), index=True
    )
    field_name: Mapped[str] = mapped_column(String(80), nullable=False)
    source_value: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    override_value: Mapped[Any | None] = mapped_column(JSON, nullable=False)
    overridden_by: Mapped[str] = mapped_column(
        String(120), default="local-user", nullable=False
    )
    overridden_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)

    activity: Mapped[ActivityWindow] = relationship(back_populates="field_overrides")
