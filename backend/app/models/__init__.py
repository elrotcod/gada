"""Import all models so SQLAlchemy's registry is complete."""

from app.models.activities import (
    ActivityFieldOverride,
    ActivityWindow,
    activity_service_companies,
    activity_service_types,
)
from app.models.base import Base, TimestampMixin, utcnow
from app.models.companies import (
    ServiceCompany,
    ServiceType,
    company_service_types,
)
from app.models.hierarchy import Country, Customer, Project, Region, Rig, RigOwner
from app.models.integration import IncomingActivity, SourceSystem

__all__ = [
    "ActivityFieldOverride",
    "ActivityWindow",
    "Base",
    "Country",
    "Customer",
    "IncomingActivity",
    "Project",
    "Region",
    "Rig",
    "RigOwner",
    "ServiceCompany",
    "ServiceType",
    "SourceSystem",
    "TimestampMixin",
    "activity_service_companies",
    "activity_service_types",
    "company_service_types",
    "utcnow",
]
