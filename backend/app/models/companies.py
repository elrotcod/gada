"""Service company directory and service taxonomy."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, relationship, mapped_column

from app.enums import ServiceGroup, VerificationStatus
from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.activities import ActivityWindow


company_service_types = Table(
    "company_service_types",
    Base.metadata,
    Column(
        "company_id",
        ForeignKey("service_companies.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "service_type_id",
        ForeignKey("service_types.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class ServiceCompany(Base, TimestampMixin):
    __tablename__ = "service_companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(48), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    color: Mapped[str] = mapped_column(String(7), default="#334155", nullable=False)
    accent_color: Mapped[str] = mapped_column(
        String(7), default="#FFFFFF", nullable=False
    )
    text_color: Mapped[str] = mapped_column(String(7), default="#FFFFFF", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    hq_country_id: Mapped[int | None] = mapped_column(
        ForeignKey("countries.id", ondelete="RESTRICT"), index=True, nullable=True
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(
            VerificationStatus,
            native_enum=False,
            length=24,
            create_constraint=False,
        ),
        default=VerificationStatus.UNVERIFIED,
        server_default=text("'UNVERIFIED'"),
        nullable=False,
        index=True,
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    service_types: Mapped[list[ServiceType]] = relationship(
        secondary=company_service_types,
        back_populates="companies",
        order_by="ServiceType.sort_order",
    )
    activities: Mapped[list[ActivityWindow]] = relationship(
        back_populates="service_company"
    )


class ServiceType(Base, TimestampMixin):
    __tablename__ = "service_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    group: Mapped[ServiceGroup] = mapped_column(
        SAEnum(ServiceGroup, native_enum=False, length=16, create_constraint=False),
        nullable=False,
        index=True,
    )
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(
            VerificationStatus,
            native_enum=False,
            length=24,
            create_constraint=False,
        ),
        default=VerificationStatus.UNVERIFIED,
        server_default=text("'UNVERIFIED'"),
        nullable=False,
        index=True,
    )
    last_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    companies: Mapped[list[ServiceCompany]] = relationship(
        secondary=company_service_types, back_populates="service_types"
    )
