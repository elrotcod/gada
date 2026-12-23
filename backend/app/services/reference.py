"""Reference data and hierarchy tree assembly."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.enums import ActivityStatus, ServiceGroup, SyncStatus
from app.models import (
    ActivityWindow,
    Country,
    Customer,
    Project,
    Region,
    Rig,
    RigOwner,
    ServiceCompany,
    SourceSystem,
)
from app.models.activities import activity_service_companies
from app.models.companies import ServiceType
from app.schemas import (
    BootstrapResponse,
    CountryRef,
    CustomerRef,
    HierarchyTree,
    OptionRead,
    ProjectRef,
    RegionRef,
    RigOwnerRef,
    RigRef,
    ServiceCompanyRead,
    ServiceTypeRead,
    SourceSystemRead,
    TreeCountry,
    TreeCustomer,
    TreeProject,
    TreeRegion,
    TreeRig,
)

STATUS_LABELS = {
    ActivityStatus.CONFIRMED: "Confirmed",
    ActivityStatus.PLANNED: "Planned",
    ActivityStatus.PROPOSED: "Proposed",
    ActivityStatus.WATCHLIST: "Watchlist",
}

SYNC_LABELS = {
    SyncStatus.MANUAL: "Manual entry",
    SyncStatus.SYNCED: "Synced",
    SyncStatus.PENDING_REVIEW: "Pending review",
    SyncStatus.OVERRIDDEN: "Overridden locally",
    SyncStatus.CONFLICT: "Conflict",
    SyncStatus.STALE: "Stale",
    SyncStatus.ERROR: "Sync error",
}

GROUP_LABELS = {
    ServiceGroup.ML: "ML — Mud Logging",
    ServiceGroup.MWD: "MWD — Measurement While Drilling",
    ServiceGroup.LWD: "LWD — Logging While Drilling",
    ServiceGroup.DD: "DD — Directional Drilling",
    ServiceGroup.OTHERS: "Others",
}


def _company_read(company: ServiceCompany, count: int = 0) -> ServiceCompanyRead:
    data = ServiceCompanyRead.model_validate(company)
    return data.model_copy(update={"activity_count": count})


def company_activity_counts(db: Session) -> dict[int, int]:
    # An activity belongs to its primary company and every secondary company
    # without double-counting an activity that lists the same company twice.
    primary_rows = select(
        ActivityWindow.service_company_id.label("company_id"),
        ActivityWindow.id.label("activity_id"),
    )
    secondary_rows = select(
        activity_service_companies.c.company_id.label("company_id"),
        activity_service_companies.c.activity_id.label("activity_id"),
    )
    pairs = primary_rows.union_all(secondary_rows).subquery()
    rows = db.execute(
        select(pairs.c.company_id, func.count(func.distinct(pairs.c.activity_id)))
        .group_by(pairs.c.company_id)
    ).all()
    return {company_id: count for company_id, count in rows}


def list_companies(db: Session) -> list[ServiceCompanyRead]:
    companies = db.scalars(
        select(ServiceCompany)
        .options(selectinload(ServiceCompany.service_types))
        .order_by(ServiceCompany.sort_order, ServiceCompany.name)
    ).all()
    counts = company_activity_counts(db)
    return [_company_read(company, counts.get(company.id, 0)) for company in companies]


def list_source_systems(db: Session) -> list[SourceSystem]:
    return list(
        db.scalars(select(SourceSystem).order_by(SourceSystem.id)).all()
    )


def _tree_rig(
    rig: Rig, rig_counts: dict[int, int], project_counts: dict[int, int]
) -> TreeRig:
    return TreeRig(
        id=rig.id,
        code=rig.code,
        name=rig.name,
        activity_count=rig_counts.get(rig.id, 0),
        projects=[
            TreeProject(
                id=project.id,
                code=project.code,
                name=project.name,
                activity_count=project_counts.get(project.id, 0),
            )
            for project in rig.projects
        ],
    )


def build_hierarchy(db: Session) -> HierarchyTree:
    regions = db.scalars(
        select(Region)
        .options(
            selectinload(Region.countries)
            .selectinload(Country.customers)
            .selectinload(Customer.rigs)
            .selectinload(Rig.projects)
        )
        .order_by(Region.name)
    ).all()

    unassigned_rigs = db.scalars(
        select(Rig)
        .options(selectinload(Rig.projects))
        .where(Rig.customer_id.is_(None))
        .order_by(Rig.name)
    ).all()
    unassigned_by_country: dict[int, list[Rig]] = {}
    for rig in unassigned_rigs:
        unassigned_by_country.setdefault(rig.country_id, []).append(rig)

    rows = db.execute(
        select(
            ActivityWindow.region_id,
            ActivityWindow.country_id,
            ActivityWindow.customer_id,
            ActivityWindow.rig_id,
            ActivityWindow.project_id,
            func.count(ActivityWindow.id),
        )
        .group_by(
            ActivityWindow.region_id,
            ActivityWindow.country_id,
            ActivityWindow.customer_id,
            ActivityWindow.rig_id,
            ActivityWindow.project_id,
        )
    ).all()

    region_counts: dict[int, int] = {}
    country_counts: dict[int, int] = {}
    customer_counts: dict[int, int] = {}
    rig_counts: dict[int, int] = {}
    project_counts: dict[int, int] = {}

    for region_id, country_id, customer_id, rig_id, project_id, count in rows:
        region_counts[region_id] = region_counts.get(region_id, 0) + count
        country_counts[country_id] = country_counts.get(country_id, 0) + count
        customer_counts[customer_id] = customer_counts.get(customer_id, 0) + count
        rig_counts[rig_id] = rig_counts.get(rig_id, 0) + count
        project_counts[project_id] = project_counts.get(project_id, 0) + count

    tree_regions: list[TreeRegion] = []
    for region in regions:
        tree_countries: list[TreeCountry] = []
        for country in region.countries:
            tree_customers: list[TreeCustomer] = []
            for customer in country.customers:
                tree_rigs = [
                    _tree_rig(rig, rig_counts, project_counts)
                    for rig in customer.rigs
                ]
                tree_customers.append(
                    TreeCustomer(
                        id=customer.id,
                        code=customer.code,
                        name=customer.name,
                        activity_count=customer_counts.get(customer.id, 0),
                        rigs=tree_rigs,
                    )
                )
            tree_countries.append(
                TreeCountry(
                    id=country.id,
                    code=country.code,
                    name=country.name,
                    activity_count=country_counts.get(country.id, 0),
                    customers=tree_customers,
                    unassigned_rigs=[
                        _tree_rig(rig, rig_counts, project_counts)
                        for rig in unassigned_by_country.get(country.id, [])
                    ],
                )
            )
        tree_regions.append(
            TreeRegion(
                id=region.id,
                code=region.code,
                name=region.name,
                activity_count=region_counts.get(region.id, 0),
                countries=tree_countries,
            )
        )

    return HierarchyTree(regions=tree_regions)


def build_bootstrap(db: Session) -> BootstrapResponse:
    regions = db.scalars(select(Region).order_by(Region.name)).all()
    countries = db.scalars(select(Country).order_by(Country.name)).all()
    customers = db.scalars(select(Customer).order_by(Customer.name)).all()
    rigs = db.scalars(
        select(Rig)
        .options(selectinload(Rig.rig_owner))
        .order_by(Rig.name)
    ).all()
    rig_owners = db.scalars(select(RigOwner).order_by(RigOwner.name)).all()
    projects = db.scalars(select(Project).order_by(Project.name)).all()
    service_types = db.scalars(
        select(ServiceType).order_by(ServiceType.sort_order, ServiceType.name)
    ).all()
    sources = list_source_systems(db)

    return BootstrapResponse(
        regions=[
            RegionRef(id=r.id, code=r.code, name=r.name) for r in regions
        ],
        countries=[
            CountryRef(id=c.id, code=c.code, name=c.name, region_id=c.region_id)
            for c in countries
        ],
        customers=[CustomerRef.model_validate(c) for c in customers],
        rigs=[RigRef.model_validate(r) for r in rigs],
        rig_owners=[RigOwnerRef.model_validate(o) for o in rig_owners],
        projects=[
            ProjectRef(
                id=p.id,
                code=p.code,
                name=p.name,
                rig_id=p.rig_id,
                customer_id=p.customer_id,
                description=p.description,
                is_active=p.is_active,
            )
            for p in projects
        ],
        companies=list_companies(db),
        service_types=[
            ServiceTypeRead.model_validate(service_type)
            for service_type in service_types
        ],
        source_systems=[
            SourceSystemRead.model_validate(source) for source in sources
        ],
        hierarchy=build_hierarchy(db),
        activity_statuses=[
            OptionRead(value=status.value, label=STATUS_LABELS[status])
            for status in ActivityStatus
        ],
        sync_statuses=[
            OptionRead(value=status.value, label=SYNC_LABELS[status])
            for status in SyncStatus
        ],
        service_groups=[
            OptionRead(value=group.value, label=GROUP_LABELS[group])
            for group in ServiceGroup
        ],
        server_date=datetime.now(timezone.utc).date(),
    )
