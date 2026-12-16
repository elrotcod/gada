"""Idempotent development seed: reference taxonomy + Australia sample data.

The seed runs only when the database has no regions, so user edits and colours
are never overwritten on restart. ADI-labelled sample rows are illustrative and
do not imply a connection to ADI. No ADI source code or endpoint is used.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.enums import (
    ActivityStatus,
    ServiceGroup,
    SourceKind,
    SyncStatus,
)
from app.models import (
    ActivityFieldOverride,
    ActivityWindow,
    Country,
    Customer,
    Project,
    Region,
    Rig,
    ServiceCompany,
    ServiceType,
    SourceSystem,
)

SERVICE_TYPES = [
    ("ML", "Mud Logging", ServiceGroup.ML, 10),
    ("MWD", "Measurement While Drilling", ServiceGroup.MWD, 20),
    ("LWD", "Logging While Drilling", ServiceGroup.LWD, 30),
    ("DD", "Directional Drilling", ServiceGroup.DD, 40),
    ("GYRO", "Gyro Surveying", ServiceGroup.OTHERS, 50),
    ("WIRELINE", "Wireline Logging", ServiceGroup.OTHERS, 60),
    ("CEMENTING", "Cementing", ServiceGroup.OTHERS, 70),
    ("OTHER", "Other Services", ServiceGroup.OTHERS, 80),
]

COMPANIES = [
    {
        "code": "OFI",
        "name": "OFI",
        "color": "#111827",
        "accent_color": "#F2B705",
        "text_color": "#FFFFFF",
        "sort_order": 10,
        "services": ["ML", "MWD", "LWD", "OTHER"],
    },
    {
        "code": "SLB",
        "name": "SLB",
        "color": "#1E5AA8",
        "accent_color": "#7FB2F0",
        "text_color": "#FFFFFF",
        "sort_order": 20,
        "services": ["ML", "MWD", "LWD", "DD"],
    },
    {
        "code": "HALLIBURTON",
        "name": "Halliburton",
        "color": "#C8102E",
        "accent_color": "#FFB3BF",
        "text_color": "#FFFFFF",
        "sort_order": 30,
        "services": ["ML", "MWD", "DD", "CEMENTING"],
    },
    {
        "code": "GEOLOG",
        "name": "Geolog",
        "color": "#1F8A4C",
        "accent_color": "#8FE3B0",
        "text_color": "#FFFFFF",
        "sort_order": 40,
        "services": ["ML", "WIRELINE"],
    },
    {
        "code": "BAKER-HUGHES",
        "name": "Baker Hughes",
        "color": "#6B3FA0",
        "accent_color": "#C9A8F0",
        "text_color": "#FFFFFF",
        "sort_order": 50,
        "services": ["MWD", "LWD", "DD", "GYRO"],
    },
]

REGIONS = [
    ("OC", "Oceania"),
    ("AS", "Asia"),
    ("ME", "Middle East"),
    ("AF", "Africa"),
    ("EU", "Europe"),
    ("NA", "North America"),
    ("SA", "South America"),
]

COUNTRIES = [
    ("AU", "Australia", "OC", "AU"),
    ("NZ", "New Zealand", "OC", "NZ"),
    ("ID", "Indonesia", "AS", "ID"),
    ("AE", "United Arab Emirates", "ME", "AE"),
    ("US", "United States", "NA", "US"),
    ("GB", "United Kingdom", "EU", "GB"),
    ("BR", "Brazil", "SA", "BR"),
]

CUSTOMERS = [
    ("SAN", "Santos"),
    ("WDS", "Woodside Energy"),
    ("BPT", "Beach Energy"),
    ("ORG", "Origin Energy"),
    ("INPEX", "INPEX Australia"),
]

RIGS = [
    ("NTP-1", "Noble Tom Prosser", "SAN", "Noble Drilling", "Land"),
    ("ENS-970", "Ensign 970", "SAN", "Ensign Energy", "Land"),
    ("MS-1", "Valaris MS-1", "WDS", "Valaris", "Semi-submersible"),
    ("NI-1", "Noble Innovator", "WDS", "Noble Drilling", "Drillship"),
    ("AP-2", "Atlas Predator 2", "BPT", "Atlas Drilling", "Land"),
    ("WF-826", "Weatherford 826", "ORG", "Weatherford", "Land"),
    ("NSM-1", "Noble Scott Marks", "INPEX", "Noble Drilling", "Jack-up"),
]

PROJECTS = [
    ("CB26", "Cooper Basin 2026 Development", "NTP-1", "SAN"),
    ("MOO-INF", "Moomba Infill Campaign", "ENS-970", "SAN"),
    ("NWS27", "North West Shelf Campaign 2027", "MS-1", "WDS"),
    ("SCB", "Scarborough Development", "NI-1", "WDS"),
    ("PBE27", "Perth Basin Exploration 2027", "AP-2", "BPT"),
    ("SBD", "Surat Basin Development", "WF-826", "ORG"),
    ("BBA", "Browse Basin Appraisal", "NSM-1", "INPEX"),
]

# company, customer, rig, project, service types, start, end, status, title, notes
ACTIVITIES = [
    (
        "OFI",
        "SAN",
        "NTP-1",
        "CB26",
        ["ML", "MWD"],
        date(2026, 11, 16),
        date(2026, 12, 20),
        ActivityStatus.CONFIRMED,
        "Mud logging + MWD — Patchawarra appraisal",
        "Two mud loggers on site. MWD shock/vibration monitoring through the 8½\" section.",
    ),
    (
        "SLB",
        "SAN",
        "NTP-1",
        "CB26",
        ["LWD", "DD"],
        date(2026, 12, 1),
        date(2027, 1, 31),
        ActivityStatus.CONFIRMED,
        "LWD + directional drilling — horizontal well",
        "Rotary steerable BHA planned. LWD triple-combo for geosteering.",
    ),
    (
        "HALLIBURTON",
        "SAN",
        "ENS-970",
        "MOO-INF",
        ["ML", "OTHER"],
        date(2027, 1, 10),
        date(2027, 2, 20),
        ActivityStatus.PLANNED,
        "Mud logging + cementing support",
        "Cementing crews on standby for liner jobs across three wells.",
    ),
    (
        "BAKER-HUGHES",
        "WDS",
        "MS-1",
        "NWS27",
        ["MWD", "LWD"],
        date(2026, 12, 5),
        date(2027, 2, 10),
        ActivityStatus.CONFIRMED,
        "MWD + LWD — North West Shelf campaign",
        "Deepwater BHA. Real-time data link to Perth operations centre.",
    ),
    (
        "SLB",
        "WDS",
        "MS-1",
        "NWS27",
        ["DD", "ML"],
        date(2027, 2, 1),
        date(2027, 3, 20),
        ActivityStatus.PLANNED,
        "Directional drilling + integrated mud logging",
        "Slot recovery and sidetrack programme. Weather window dependent.",
    ),
    (
        "GEOLOG",
        "WDS",
        "NI-1",
        "SCB",
        ["ML", "WIRELINE"],
        date(2027, 3, 5),
        date(2027, 5, 15),
        ActivityStatus.PROPOSED,
        "Geological services — Scarborough development",
        "Proposal under review; formation evaluation scope still being finalised.",
    ),
    (
        "OFI",
        "BPT",
        "AP-2",
        "PBE27",
        ["MWD", "LWD"],
        date(2027, 1, 20),
        date(2027, 3, 1),
        ActivityStatus.PLANNED,
        "MWD + LWD — Perth Basin exploration",
        "Exploration well with tight margins. Survey management included.",
    ),
    (
        "HALLIBURTON",
        "BPT",
        "AP-2",
        "PBE27",
        ["DD", "OTHER"],
        date(2027, 3, 1),
        date(2027, 4, 10),
        ActivityStatus.PROPOSED,
        "Directional drilling + cementing",
        "Contingent on Phase 2 approval after exploration results.",
    ),
    (
        "BAKER-HUGHES",
        "ORG",
        "WF-826",
        "SBD",
        ["LWD", "MWD"],
        date(2027, 4, 1),
        date(2027, 6, 30),
        ActivityStatus.WATCHLIST,
        "LWD + MWD — Surat Basin development",
        "Early commercial discussion. Operator reviewing bundled service model.",
    ),
    (
        "SLB",
        "ORG",
        "WF-826",
        "SBD",
        ["DD", "ML"],
        date(2027, 5, 15),
        date(2027, 7, 10),
        ActivityStatus.PROPOSED,
        "Integrated drilling services — Surat Basin",
        "Proposal submitted. Competitor pricing expected to be aggressive.",
    ),
    (
        "GEOLOG",
        "INPEX",
        "NSM-1",
        "BBA",
        ["ML", "OTHER"],
        date(2027, 8, 1),
        date(2027, 10, 15),
        ActivityStatus.WATCHLIST,
        "Mud logging — Browse Basin appraisal",
        "Long-lead offshore campaign. Geolog position not yet confirmed.",
    ),
    (
        "OFI",
        "INPEX",
        "NSM-1",
        "BBA",
        ["MWD", "LWD"],
        date(2027, 9, 1),
        date(2027, 11, 20),
        ActivityStatus.PROPOSED,
        "MWD + LWD — Browse Basin appraisal",
        "Indicative scope only. Awaiting rig contract award.",
    ),
    (
        "HALLIBURTON",
        "WDS",
        "NI-1",
        "SCB",
        ["DD", "ML"],
        date(2027, 1, 5),
        date(2027, 2, 28),
        ActivityStatus.PLANNED,
        "Directional drilling + mud logging — Scarborough",
        "Interface with subsea completion schedule to be confirmed.",
    ),
    (
        "GEOLOG",
        "BPT",
        "AP-2",
        "PBE27",
        ["ML", "OTHER"],
        date(2027, 6, 1),
        date(2027, 7, 20),
        ActivityStatus.WATCHLIST,
        "Mud logging — Perth Basin follow-up",
        "Follow-up well contingent on 2027 exploration success.",
    ),
]


def seed_if_empty(db: Session) -> bool:
    """Seed reference and sample data only when the database is empty."""

    existing_regions = db.scalar(select(func.count(Region.id))) or 0
    if existing_regions:
        return False

    now = datetime.now(timezone.utc)

    sources = {
        "MANUAL": SourceSystem(
            code="MANUAL",
            name="Manual input",
            kind=SourceKind.MANUAL,
            description="Activity windows entered directly in GADA",
            is_enabled=True,
        ),
        "ADI": SourceSystem(
            code="ADI",
            name="Aurvin Drilling Intelligence (ADI)",
            kind=SourceKind.ADI_API,
            description="Intelligence source. Integration is prepared but not connected.",
            base_url="https://adi.example.com/api/v1",
            auth_type="api_key",
            is_enabled=False,
        ),
        "EXTERNAL_API": SourceSystem(
            code="EXTERNAL_API",
            name="External partner API",
            kind=SourceKind.EXTERNAL_API,
            description="Reserved for future partner feed connections",
            is_enabled=False,
        ),
        "EXCEL_IMPORT": SourceSystem(
            code="EXCEL_IMPORT",
            name="Excel import",
            kind=SourceKind.EXCEL_IMPORT,
            description="Reserved for future spreadsheet ingestion",
            is_enabled=False,
        ),
    }
    db.add_all(sources.values())

    service_types: dict[str, ServiceType] = {}
    for code, name, group, order in SERVICE_TYPES:
        service_type = ServiceType(
            code=code,
            name=name,
            group=group,
            sort_order=order,
            description=None,
        )
        service_types[code] = service_type
        db.add(service_type)

    companies: dict[str, ServiceCompany] = {}
    for item in COMPANIES:
        company = ServiceCompany(
            code=item["code"],
            name=item["name"],
            color=item["color"],
            accent_color=item["accent_color"],
            text_color=item["text_color"],
            sort_order=item["sort_order"],
            service_types=[service_types[code] for code in item["services"]],
        )
        companies[company.code] = company
        db.add(company)

    regions: dict[str, Region] = {}
    for code, name in REGIONS:
        region = Region(code=code, name=name)
        regions[code] = region
        db.add(region)

    countries: dict[str, Country] = {}
    for code, name, region_code, iso in COUNTRIES:
        country = Country(
            code=code,
            name=name,
            iso_alpha2=iso,
            region=regions[region_code],
        )
        countries[code] = country
        db.add(country)

    customers: dict[str, Customer] = {}
    for code, name in CUSTOMERS:
        customer = Customer(code=code, name=name, country=countries["AU"])
        customers[code] = customer
        db.add(customer)

    rigs: dict[str, Rig] = {}
    for code, name, customer_code, contractor, rig_type in RIGS:
        rig = Rig(
            code=code,
            name=name,
            customer=customers[customer_code],
            country=countries["AU"],
            contractor=contractor,
            rig_type=rig_type,
        )
        rigs[code] = rig
        db.add(rig)

    projects: dict[str, Project] = {}
    for code, name, rig_code, customer_code in PROJECTS:
        project = Project(
            code=code,
            name=name,
            rig=rigs[rig_code],
            customer=customers[customer_code],
        )
        projects[code] = project
        db.add(project)

    db.flush()

    for index, (
        company_code,
        customer_code,
        rig_code,
        project_code,
        type_codes,
        start,
        end,
        status,
        title,
        notes,
    ) in enumerate(ACTIVITIES, start=1):
        company = companies[company_code]
        activity = ActivityWindow(
            gad_activity_id=f"GAD-AU{index:04d}",
            title=title,
            region_id=regions["OC"].id,
            country_id=countries["AU"].id,
            customer_id=customers[customer_code].id,
            rig_id=rigs[rig_code].id,
            project_id=projects[project_code].id,
            service_company_id=company.id,
            start_date=start,
            end_date=end,
            status=status,
            notes=notes,
            source_system_id=sources["MANUAL"].id,
            sync_status=SyncStatus.MANUAL,
            is_manually_verified=False,
            service_types=[service_types[code] for code in type_codes],
        )
        db.add(activity)

    # Two illustrative ADI-sourced windows demonstrate the hybrid model.
    adi = sources["ADI"]
    adi_one = ActivityWindow(
        gad_activity_id="GAD-ADI0000001",
        title="Mud logging — Moomba infill (ADI observed)",
        region_id=regions["OC"].id,
        country_id=countries["AU"].id,
        customer_id=customers["SAN"].id,
        rig_id=rigs["ENS-970"].id,
        project_id=projects["MOO-INF"].id,
        service_company_id=companies["OFI"].id,
        start_date=date(2026, 11, 1),
        end_date=date(2026, 12, 15),
        status=ActivityStatus.CONFIRMED,
        notes=(
            "Verified against Santos daily reports. Coverage extended to "
            "24 December pending final program."
        ),
        source_system_id=adi.id,
        external_source_id="ADI-DEMO-1001",
        source_status="Confirmed",
        source_confidence=0.86,
        source_url="https://adi.example.com/activities/ADI-DEMO-1001",
        source_version="2026.11.28-1",
        source_payload={
            "title": "Mud logging — Moomba infill",
            "start_date": "2026-11-01",
            "end_date": "2026-12-15",
            "status": "Confirmed",
            "service_types": ["ML"],
        },
        source_observed_at=now,
        last_synced_at=now,
        sync_status=SyncStatus.OVERRIDDEN,
        is_manually_verified=True,
        service_types=[service_types["ML"]],
    )
    adi_two = ActivityWindow(
        gad_activity_id="GAD-ADI0000002",
        title="MWD — Moomba infill (ADI observed)",
        region_id=regions["OC"].id,
        country_id=countries["AU"].id,
        customer_id=customers["SAN"].id,
        rig_id=rigs["ENS-970"].id,
        project_id=projects["MOO-INF"].id,
        service_company_id=companies["BAKER-HUGHES"].id,
        start_date=date(2026, 12, 10),
        end_date=date(2027, 1, 15),
        status=ActivityStatus.PLANNED,
        notes="Awaiting confirmation of BHA make-up date.",
        source_system_id=adi.id,
        external_source_id="ADI-DEMO-1002",
        source_status="Planned",
        source_confidence=0.72,
        source_url="https://adi.example.com/activities/ADI-DEMO-1002",
        source_version="2026.12.02-2",
        source_payload={
            "title": "MWD — Moomba infill",
            "start_date": "2026-12-10",
            "end_date": "2027-01-15",
            "status": "Planned",
            "service_types": ["MWD"],
        },
        source_observed_at=now,
        last_synced_at=now,
        sync_status=SyncStatus.SYNCED,
        is_manually_verified=False,
        service_types=[service_types["MWD"]],
    )
    db.add_all([adi_one, adi_two])
    db.flush()

    db.add(
        ActivityFieldOverride(
            activity_id=adi_one.id,
            field_name="notes",
            source_value="ADI reported ML coverage",
            override_value=(
                "Verified against Santos daily reports. Coverage extended to "
                "24 December pending final program."
            ),
            overridden_by="local-user",
            overridden_at=now,
            note="Sample of a field-level local override.",
        )
    )

    db.commit()
    return True
