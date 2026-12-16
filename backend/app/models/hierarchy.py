"""Global geographic and operational hierarchy.

Region -> Country -> Customer -> Rig -> Project
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, relationship, mapped_column

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.activities import ActivityWindow


class Region(Base, TimestampMixin):
    __tablename__ = "regions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)

    countries: Mapped[list[Country]] = relationship(
        back_populates="region", order_by="Country.name"
    )


class Country(Base, TimestampMixin):
    __tablename__ = "countries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    region_id: Mapped[int] = mapped_column(
        ForeignKey("regions.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    iso_alpha2: Mapped[str | None] = mapped_column(String(2), nullable=True)

    region: Mapped[Region] = relationship(back_populates="countries")
    customers: Mapped[list[Customer]] = relationship(
        back_populates="country", order_by="Customer.name"
    )


class Customer(Base, TimestampMixin):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    country_id: Mapped[int] = mapped_column(
        ForeignKey("countries.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    country: Mapped[Country] = relationship(back_populates="customers")
    rigs: Mapped[list[Rig]] = relationship(
        back_populates="customer", order_by="Rig.name"
    )
    projects: Mapped[list[Project]] = relationship(back_populates="customer")


class Rig(Base, TimestampMixin):
    __tablename__ = "rigs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    country_id: Mapped[int] = mapped_column(
        ForeignKey("countries.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(48), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    contractor: Mapped[str | None] = mapped_column(String(160), nullable=True)
    rig_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    customer: Mapped[Customer] = relationship(back_populates="rigs")
    country: Mapped[Country] = relationship()
    projects: Mapped[list[Project]] = relationship(
        back_populates="rig", order_by="Project.name"
    )


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rig_id: Mapped[int] = mapped_column(
        ForeignKey("rigs.id", ondelete="RESTRICT"), index=True
    )
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(48), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    rig: Mapped[Rig] = relationship(back_populates="projects")
    customer: Mapped[Customer] = relationship(back_populates="projects")
    activities: Mapped[list[ActivityWindow]] = relationship(back_populates="project")
