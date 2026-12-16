"""Pydantic request/response models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.enums import (
    ActivityStatus,
    ChangeType,
    QueueStatus,
    ServiceGroup,
    SyncStatus,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------------


class EntityRef(ORMModel):
    id: int
    code: str
    name: str


class RegionRef(EntityRef):
    pass


class CountryRef(EntityRef):
    region_id: int


class CustomerRef(EntityRef):
    country_id: int


class RigRef(EntityRef):
    customer_id: int
    country_id: int


class ProjectRef(EntityRef):
    rig_id: int
    customer_id: int


class ServiceTypeRead(ORMModel):
    id: int
    code: str
    name: str
    group: ServiceGroup
    sort_order: int
    is_active: bool


class ServiceCompanyRead(ORMModel):
    id: int
    code: str
    name: str
    color: str
    accent_color: str
    text_color: str
    is_active: bool
    sort_order: int
    service_types: list[ServiceTypeRead] = Field(default_factory=list)
    activity_count: int = 0


class SourceSystemRead(ORMModel):
    id: int
    code: str
    name: str
    kind: str
    description: str | None = None
    base_url: str | None = None
    auth_type: str | None = None
    is_enabled: bool


class OptionRead(BaseModel):
    value: str
    label: str


# ---------------------------------------------------------------------------
# Activities
# ---------------------------------------------------------------------------


class ActivityRead(ORMModel):
    id: int
    gad_activity_id: str
    title: str

    region_id: int
    country_id: int
    customer_id: int
    rig_id: int
    project_id: int
    service_company_id: int

    start_date: date
    end_date: date
    status: ActivityStatus
    notes: str | None = None

    region: RegionRef
    country: CountryRef
    customer: CustomerRef
    rig: RigRef
    project: ProjectRef
    service_company: ServiceCompanyRead
    service_types: list[ServiceTypeRead] = Field(default_factory=list)

    source_system: SourceSystemRead
    external_source_id: str | None = None
    source_status: str | None = None
    source_confidence: float | None = None
    source_url: str | None = None
    source_version: str | None = None
    source_observed_at: datetime | None = None
    last_synced_at: datetime | None = None
    source_removed_at: datetime | None = None
    sync_status: SyncStatus
    is_manually_verified: bool
    field_override_count: int = 0

    created_at: datetime
    updated_at: datetime


class ActivityCreate(BaseModel):
    title: str | None = Field(default=None, max_length=240)
    region_id: int
    country_id: int
    customer_id: int
    rig_id: int
    project_id: int
    service_company_id: int
    service_type_ids: list[int] = Field(min_length=1)
    start_date: date
    end_date: date
    status: ActivityStatus = ActivityStatus.PROPOSED
    notes: str | None = None

    source_system_code: str = "MANUAL"
    external_source_id: str | None = Field(default=None, max_length=160)
    source_status: str | None = Field(default=None, max_length=80)
    source_confidence: float | None = Field(default=None, ge=0, le=1)
    source_url: str | None = Field(default=None, max_length=1000)
    source_version: str | None = Field(default=None, max_length=80)
    source_observed_at: datetime | None = None
    source_payload: dict[str, Any] | None = None
    last_synced_at: datetime | None = None
    is_manually_verified: bool = False

    @model_validator(mode="after")
    def check_dates(self) -> ActivityCreate:
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class ActivityUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=240)
    region_id: int | None = None
    country_id: int | None = None
    customer_id: int | None = None
    rig_id: int | None = None
    project_id: int | None = None
    service_company_id: int | None = None
    service_type_ids: list[int] | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: ActivityStatus | None = None
    notes: str | None = None

    source_system_code: str | None = None
    external_source_id: str | None = Field(default=None, max_length=160)
    source_status: str | None = Field(default=None, max_length=80)
    source_confidence: float | None = Field(default=None, ge=0, le=1)
    source_url: str | None = Field(default=None, max_length=1000)
    source_version: str | None = Field(default=None, max_length=80)
    source_observed_at: datetime | None = None
    source_payload: dict[str, Any] | None = None
    last_synced_at: datetime | None = None
    is_manually_verified: bool | None = None


class OverrideRead(ORMModel):
    id: int
    activity_id: int
    field_name: str
    source_value: Any | None = None
    override_value: Any | None = None
    overridden_by: str
    overridden_at: datetime
    note: str | None = None


class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    code: str | None = Field(default=None, max_length=48)
    color: str = Field(default="#334155", pattern=r"^#[0-9a-fA-F]{6}$")
    accent_color: str = Field(default="#FFFFFF", pattern=r"^#[0-9a-fA-F]{6}$")
    text_color: str = Field(default="#FFFFFF", pattern=r"^#[0-9a-fA-F]{6}$")
    service_type_ids: list[int] = Field(default_factory=list)
    is_active: bool = True
    sort_order: int = 100


class CompanyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    code: str | None = Field(default=None, max_length=48)
    color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    accent_color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    text_color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    service_type_ids: list[int] | None = None
    is_active: bool | None = None
    sort_order: int | None = None


# ---------------------------------------------------------------------------
# Hybrid navigation / bootstrap
# ---------------------------------------------------------------------------


class TreeProject(EntityRef):
    activity_count: int = 0


class TreeRig(EntityRef):
    activity_count: int = 0
    projects: list[TreeProject] = Field(default_factory=list)


class TreeCustomer(EntityRef):
    activity_count: int = 0
    rigs: list[TreeRig] = Field(default_factory=list)


class TreeCountry(EntityRef):
    activity_count: int = 0
    customers: list[TreeCustomer] = Field(default_factory=list)


class TreeRegion(EntityRef):
    activity_count: int = 0
    countries: list[TreeCountry] = Field(default_factory=list)


class HierarchyTree(BaseModel):
    regions: list[TreeRegion]


class BootstrapResponse(BaseModel):
    regions: list[RegionRef]
    countries: list[CountryRef]
    customers: list[CustomerRef]
    rigs: list[RigRef]
    projects: list[ProjectRef]
    companies: list[ServiceCompanyRead]
    service_types: list[ServiceTypeRead]
    source_systems: list[SourceSystemRead]
    hierarchy: HierarchyTree
    activity_statuses: list[OptionRead]
    sync_statuses: list[OptionRead]
    service_groups: list[OptionRead]
    server_date: date


# ---------------------------------------------------------------------------
# Integration queue
# ---------------------------------------------------------------------------


class IncomingActivityCreate(BaseModel):
    source_system_code: str
    external_source_id: str = Field(min_length=1, max_length=160)
    payload: dict[str, Any]
    event_type: ChangeType = ChangeType.UPSERT
    source_version: str | None = Field(default=None, max_length=80)
    source_url: str | None = Field(default=None, max_length=1000)
    external_updated_at: datetime | None = None


class IncomingActivityRead(ORMModel):
    id: int
    source_system_id: int
    external_source_id: str
    event_type: ChangeType
    payload: dict[str, Any]
    source_version: str | None = None
    source_url: str | None = None
    external_updated_at: datetime | None = None
    received_at: datetime
    status: QueueStatus
    duplicate_detected: bool
    duplicate_of_activity_id: int | None = None
    applied_activity_id: int | None = None
    error_message: str | None = None
    processed_at: datetime | None = None
    source_system: SourceSystemRead


class MessageResponse(BaseModel):
    detail: str
