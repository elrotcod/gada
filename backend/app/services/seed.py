"""Idempotent development seed: reference taxonomy + Australia sample data.

The seed runs only when the database has no regions, so user edits and colours
are never overwritten on restart. ADI-labelled sample rows are illustrative and
do not imply a connection to ADI. No ADI source code or endpoint is used.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.enums import (
    ActivityStatus,
    ServiceGroup,
    SourceKind,
    SyncStatus,
    VerificationStatus,
)
from app.models import (
    ActivityWindow,
    Country,
    Customer,
    Project,
    Region,
    Rig,
    RigOwner,
    ServiceCompany,
    ServiceType,
    SourceSystem,
)
from app.services.seed_regions import (
    REGIONAL_CUSTOMERS,
    REGIONAL_RIG_OWNERS,
    REGIONAL_RIGS,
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
    ("SUBSEA", "Subsea Systems", ServiceGroup.OTHERS, 90),
    ("COMPLETIONS", "Completions", ServiceGroup.OTHERS, 100),
    ("EQUIPMENT", "Drilling Equipment", ServiceGroup.OTHERS, 110),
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
    # Middle East (UAE already present)
    ("SA", "Saudi Arabia", "ME", "SA"),
    ("QA", "Qatar", "ME", "QA"),
    ("KW", "Kuwait", "ME", "KW"),
    ("OM", "Oman", "ME", "OM"),
    ("BH", "Bahrain", "ME", "BH"),
    ("IQ", "Iraq", "ME", "IQ"),
    ("IR", "Iran", "ME", "IR"),
    # Asia and South-East Asia (Indonesia already present)
    ("IN", "India", "AS", "IN"),
    ("PK", "Pakistan", "AS", "PK"),
    ("BD", "Bangladesh", "AS", "BD"),
    ("CN", "China", "AS", "CN"),
    ("JP", "Japan", "AS", "JP"),
    ("MM", "Myanmar", "AS", "MM"),
    ("MY", "Malaysia", "AS", "MY"),
    ("TH", "Thailand", "AS", "TH"),
    ("VN", "Vietnam", "AS", "VN"),
    ("BN", "Brunei", "AS", "BN"),
    ("PH", "Philippines", "AS", "PH"),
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
        ActivityStatus.PLANNED,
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
        ActivityStatus.PLANNED,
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
        ActivityStatus.PLANNED,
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
        "SAMPLE": SourceSystem(
            code="SAMPLE",
            name="Illustrative sample data",
            kind=SourceKind.MANUAL,
            description=(
                "Seeded demonstration records — illustrative only, not "
                "verified operational intelligence."
            ),
            is_enabled=True,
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
            source_system_id=sources["SAMPLE"].id,
            sync_status=SyncStatus.MANUAL,
            is_manually_verified=False,
            service_types=[service_types[code] for code in type_codes],
            service_companies=[company],
        )
        db.add(activity)

    # Two illustrative ADI-labelled windows demonstrate the hybrid model.
    # They are unverified sample records: no ADI connection exists and no
    # field is marked locally verified until a GADA user explicitly edits it.
    adi = sources["ADI"]
    adi_one = ActivityWindow(
        gad_activity_id="GAD-ADI0000001",
        title="Mud logging — Moomba infill (illustrative ADI sample)",
        region_id=regions["OC"].id,
        country_id=countries["AU"].id,
        customer_id=customers["SAN"].id,
        rig_id=rigs["ENS-970"].id,
        project_id=projects["MOO-INF"].id,
        service_company_id=companies["OFI"].id,
        start_date=date(2026, 11, 1),
        end_date=date(2026, 12, 15),
        status=ActivityStatus.PROPOSED,
        notes=(
            "Illustrative ADI sample — unverified, not confirmed. "
            "Demonstration record only; not sourced from Santos or ADI."
        ),
        source_system_id=adi.id,
        external_source_id="ADI-DEMO-1001",
        source_status="Illustrative sample — unverified",
        source_confidence=None,
        source_url=None,
        source_version="sample-2026.11.28-1",
        source_payload={
            "title": "Mud logging — Moomba infill",
            "start_date": "2026-11-01",
            "end_date": "2026-12-15",
            "status": "Illustrative sample — unverified",
            "service_types": ["ML"],
            "illustrative": True,
            "notes": "Illustrative ADI source note — unverified sample.",
        },
        source_observed_at=now,
        last_synced_at=now,
        sync_status=SyncStatus.SYNCED,
        is_manually_verified=False,
        service_types=[service_types["ML"]],
        service_companies=[companies["OFI"]],
    )
    adi_two = ActivityWindow(
        gad_activity_id="GAD-ADI0000002",
        title="MWD — Moomba infill (illustrative ADI sample)",
        region_id=regions["OC"].id,
        country_id=countries["AU"].id,
        customer_id=customers["SAN"].id,
        rig_id=rigs["ENS-970"].id,
        project_id=projects["MOO-INF"].id,
        service_company_id=companies["BAKER-HUGHES"].id,
        start_date=date(2026, 12, 10),
        end_date=date(2027, 1, 15),
        status=ActivityStatus.PROPOSED,
        notes=(
            "Illustrative ADI sample — unverified, not confirmed. "
            "Demonstration record only; not sourced from Santos or ADI."
        ),
        source_system_id=adi.id,
        external_source_id="ADI-DEMO-1002",
        source_status="Illustrative sample — unverified",
        source_confidence=None,
        source_url=None,
        source_version="sample-2026.12.02-2",
        source_payload={
            "title": "MWD — Moomba infill",
            "start_date": "2026-12-10",
            "end_date": "2027-01-15",
            "status": "Illustrative sample — unverified",
            "service_types": ["MWD"],
            "illustrative": True,
            "notes": "Illustrative ADI source note — unverified sample.",
        },
        source_observed_at=now,
        last_synced_at=now,
        sync_status=SyncStatus.SYNCED,
        is_manually_verified=False,
        service_types=[service_types["MWD"]],
        service_companies=[companies["BAKER-HUGHES"]],
    )
    db.add_all([adi_one, adi_two])
    db.flush()

    db.commit()
    seed_master_data(db)
    return True


# ---------------------------------------------------------------------------
# Master directories (Australia first)
# ---------------------------------------------------------------------------

VERIFIED_AT = datetime(2026, 12, 16, tzinfo=timezone.utc)
RESEARCH_NOTE = "Reviewed 16 Dec 2026"
NZPM_PERMIT_SOURCE_URL = (
    "https://gis.nzpam.govt.nz/server/rest/services/Public/"
    "Permits_Petroleum_Layers/FeatureServer/1"
)

EXISTING_COMPANY_PROFILES = {
    "OFI": {
        "status": VerificationStatus.UNVERIFIED,
        "notes": (
            "Retained seed company. No authoritative company website was "
            "identified during verification."
        ),
    },
    "SLB": {
        "website": "https://www.slb.com/",
        "source_url": "https://www.slb.com/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official SLB website reachable. {RESEARCH_NOTE}.",
    },
    "HALLIBURTON": {
        "website": "https://www.halliburton.com/",
        "source_url": "https://www.halliburton.com/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official Halliburton website reachable. {RESEARCH_NOTE}.",
    },
    "GEOLOG": {
        "website": "https://www.geolog.com/",
        "source_url": "https://www.geolog.com/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official Geolog website reachable. {RESEARCH_NOTE}.",
    },
    "BAKER-HUGHES": {
        "website": "https://www.bakerhughes.com/",
        "source_url": "https://www.bakerhughes.com/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official Baker Hughes website reachable. {RESEARCH_NOTE}.",
    },
}

MASTER_COMPANIES = [
    {
        "code": "WEATHERFORD",
        "name": "Weatherford",
        "color": "#B91C1C",
        "accent_color": "#FCA5A5",
        "sort_order": 60,
        "services": ["DD", "MWD", "LWD", "COMPLETIONS"],
        "hq_country": "US",
        "website": "https://www.weatherford.com/",
        "source_url": "https://www.weatherford.com/",
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Weatherford official site blocked automated checks (HTTP 403) on "
            "16 Dec 2026; identity and service scope retained from public "
            "company references."
        ),
    },
    {
        "code": "NOV",
        "name": "NOV",
        "color": "#123B7A",
        "accent_color": "#7EA6E0",
        "sort_order": 70,
        "services": ["EQUIPMENT", "MWD"],
        "hq_country": "US",
        "website": "https://www.nov.com/",
        "source_url": "https://www.nov.com/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official NOV website reachable. {RESEARCH_NOTE}.",
    },
    {
        "code": "EXPRO",
        "name": "Expro",
        "color": "#0F766E",
        "accent_color": "#5EEAD4",
        "sort_order": 80,
        "services": ["SUBSEA", "COMPLETIONS", "EQUIPMENT"],
        "hq_country": "GB",
        "website": "https://www.expro.com/",
        "source_url": "https://www.expro.com/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official Expro website reachable. {RESEARCH_NOTE}.",
    },
    {
        "code": "TECHNIPFMC",
        "name": "TechnipFMC",
        "color": "#102A56",
        "accent_color": "#93B4E8",
        "sort_order": 90,
        "services": ["SUBSEA", "COMPLETIONS", "EQUIPMENT"],
        "hq_country": "US",
        "website": "https://www.technipfmc.com/",
        "source_url": "https://www.technipfmc.com/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official TechnipFMC website reachable. {RESEARCH_NOTE}.",
    },
    {
        "code": "SAIPEM",
        "name": "Saipem",
        "color": "#C2410C",
        "accent_color": "#FDBA74",
        "sort_order": 100,
        "services": ["DD", "SUBSEA", "COMPLETIONS"],
        "hq_country": None,
        "website": "https://www.saipem.com/",
        "source_url": "https://www.saipem.com/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official Saipem website reachable. {RESEARCH_NOTE}.",
    },
]

MASTER_RIG_OWNERS = [
    {
        "code": "NOBLE",
        "name": "Noble Corporation",
        "country": "US",
        "website": "https://noblecorp.com/",
        "source_url": (
            "https://noblecorp.com/our-investors/reports-filings/"
            "fleet-status-report/"
        ),
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Noble fleet status report and rig pages reviewed 16 Dec 2026. "
            "Ownership is kept separate from the operating customer."
        ),
    },
    {
        "code": "TRANSOCEAN",
        "name": "Transocean",
        "country": None,
        "website": "https://www.deepwater.com/",
        "source_url": "https://www.deepwater.com/investors/fleet-status-report",
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Transocean fleet status report (November 2026) and rig pages "
            "reviewed. Global offshore contractor; headquarters not asserted "
            "in the local country list."
        ),
    },
    {
        "code": "VALARIS",
        "name": "Valaris (legacy fleet)",
        "country": None,
        "website": "https://www.valaris.com/",
        "source_url": (
            "https://www.deepwater.com/documents/FleetStatusReport/2026/"
            "Legacy%20VAL/11022026-Fleet-Status-Report_FINAL.pdf"
        ),
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Valaris fleet status report dated 2 Nov 2026 is published in "
            "Transocean's legacy fleet library; valaris.com redirects to "
            "Transocean. Confirm the post-combination contracting entity "
            "before treating Valaris as a separate owner."
        ),
    },
    {
        "code": "ENSIGN",
        "name": "Ensign Energy Services",
        "country": None,
        "website": "https://www.ensignenergy.com/",
        "source_url": "https://www.ensignenergy.com/",
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Ensign Energy official site could not be reached during "
            "verification on 16 Dec 2026; fleet and Australian operations "
            "remain unconfirmed."
        ),
    },
    {
        "code": "VENTIA",
        "name": "Ventia (Easternwell)",
        "country": "AU",
        "website": "https://www.ventia.com/",
        "source_url": (
            "https://www.ventia.com/what-we-do/capabilities/"
            "rig-and-well-services"
        ),
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Ventia describes its Rig & Well Services business as Australia's "
            "largest provider of onshore drilling and well servicing. "
            "Individual rig names are not listed, so none are invented here."
        ),
    },
    {
        "code": "SAVANNA",
        "name": "Savanna Drilling (Total Energy Services)",
        "country": None,
        "website": "https://www.totalenergy.ca/",
        "source_url": "https://www.totalenergy.ca/",
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Savanna is presented as part of Total Energy Services. "
            "Australian fleet and current contracts were not confirmed from "
            "the public homepage."
        ),
    },
    {
        "code": "TODD-NZ",
        "name": "Todd Energy",
        "country": "NZ",
        "website": "https://toddenergy.co.nz/",
        "source_url": "https://toddenergy.co.nz/our-business/",
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Verified rig owner. Official Todd business page records "
            "acquisition of its own Big Ben drilling rig. The rig itself is "
            "not added in Increment A. Reviewed 16 Dec 2026."
        ),
    },
] + REGIONAL_RIG_OWNERS

EXISTING_CUSTOMER_PROFILES = {
    "SAN": {
        "website": "https://www.santos.com/",
        "source_url": "https://www.santos.com/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official Santos website reachable. {RESEARCH_NOTE}.",
    },
    "WDS": {
        "website": "https://www.woodside.com/",
        "source_url": (
            "https://noblecorp.com/our-investors/reports-filings/"
            "fleet-status-report/"
        ),
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Woodside is named as the operator on Noble's 2026 fleet status "
            "report. Woodside's own site blocked automated checks (HTTP 403) "
            "on 16 Dec 2026."
        ),
    },
    "BPT": {
        "website": "https://www.beachenergy.com.au/",
        "source_url": "https://www.beachenergy.com.au/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official Beach Energy website reachable. {RESEARCH_NOTE}.",
    },
    "ORG": {
        "website": "https://www.originenergy.com.au/",
        "source_url": "https://www.originenergy.com.au/",
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Origin Energy domain retained, but automated checks returned "
            "HTTP 404/blocked responses on 16 Dec 2026."
        ),
    },
    "INPEX": {
        "website": "https://www.inpex.com.au/",
        "source_url": "https://www.inpex.com.au/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official INPEX Australia website reachable. {RESEARCH_NOTE}.",
    },
}

MASTER_CUSTOMERS = [
    {
        "code": "CVX",
        "name": "Chevron Australia",
        "country": "AU",
        "website": "https://australia.chevron.com/",
        "source_url": "https://australia.chevron.com/",
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Chevron Australia official site blocked automated checks "
            "(HTTP 403) on 16 Dec 2026."
        ),
    },
    {
        "code": "SHELL",
        "name": "Shell Australia",
        "country": "AU",
        "website": "https://www.shell.com.au/",
        "source_url": "https://www.shell.com.au/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official Shell Australia website reachable. {RESEARCH_NOTE}.",
    },
    {
        "code": "COOPER",
        "name": "Cooper Energy",
        "country": "AU",
        "website": "https://www.cooperenergy.com.au/",
        "source_url": "https://www.cooperenergy.com.au/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official Cooper Energy website reachable. {RESEARCH_NOTE}.",
    },
    {
        "code": "TAMB",
        "name": "Tamboran Resources",
        "country": "AU",
        "website": "https://www.tamboran.com/",
        "source_url": "https://www.tamboran.com/",
        "status": VerificationStatus.VERIFIED,
        "notes": f"Official Tamboran website reachable. {RESEARCH_NOTE}.",
    },
    {
        "code": "STRIKE",
        "name": "Strike Energy",
        "country": "AU",
        "website": "https://www.strikeenergy.com.au/",
        "source_url": "https://www.strikeenergy.com.au/",
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Strike Energy site returned HTTP 429 (rate limited) during "
            "automated checks on 16 Dec 2026."
        ),
    },
    {
        "code": "EMPIRE",
        "name": "Empire Energy",
        "country": "AU",
        "website": "https://www.empireenergygroup.com.au/",
        "source_url": "https://www.empireenergygroup.com.au/",
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Empire Energy domain retained, but the site was unreachable "
            "during automated checks on 16 Dec 2026."
        ),
    },
    {
        "code": "ESSO",
        "name": "Esso Australia",
        "country": "AU",
        "website": "https://www.esso.com.au/",
        "source_url": "https://www.esso.com.au/",
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Esso Australia domain retained, but the site was unreachable "
            "during automated checks on 16 Dec 2026."
        ),
    },
    {
        "code": "TODD-NZ",
        "name": "Todd Energy",
        "country": "NZ",
        "website": "https://toddenergy.co.nz/",
        "source_url": "https://toddenergy.co.nz/our-business/",
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Verified operator and 100% New Zealand owned/operated. Official "
            "Todd business page reviewed 16 Dec 2026."
        ),
    },
    {
        "code": "OMV-NZ",
        "name": "OMV New Zealand",
        "country": "NZ",
        "website": "https://www.omv.co.nz/",
        "source_url": "https://www.omv.com/en/omv-in-new-zealand",
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Verified New Zealand operator. Official OMV New Zealand page "
            "confirms active operations and operated interests in Maari, "
            "Pohokura and Maui. Reviewed 16 Dec 2026."
        ),
    },
    {
        "code": "BEACH-NZ",
        "name": "Beach Energy Resources NZ (Kupe) Limited",
        "country": "NZ",
        "website": "https://beachenergy.com.au/",
        "source_url": "https://beachenergy.com.au/new-zealand/",
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Verified operator of the Kupe field and gas processing plant. "
            "Distinct legal operator record from Beach Energy Australia; no "
            "group relationship asserted. Reviewed 16 Dec 2026."
        ),
    },
    {
        "code": "WESTSIDE-NZ",
        "name": "Westside New Zealand",
        "country": "NZ",
        "website": None,
        "source_url": NZPM_PERMIT_SOURCE_URL,
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Verified operator in the official NZP&M active petroleum permit "
            "layer for PMP 38155 Kauri and PMP 38151 Rimu. Corporate website "
            "not independently verified. Reviewed 16 Dec 2026."
        ),
    },
    {
        "code": "CHEAL-NZ",
        "name": "Cheal Petroleum",
        "country": "NZ",
        "website": None,
        "source_url": NZPM_PERMIT_SOURCE_URL,
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Verified operator in the official NZP&M active petroleum permit "
            "layer for PMP 38156 Cheal and Cardiff and PMP 60291 Cheal East. "
            "Corporate website not independently verified. Reviewed 16 Dec "
            "2026."
        ),
    },
    {
        "code": "MATAHIO-NZ",
        "name": "Matahio NZ Onshore",
        "country": "NZ",
        "website": None,
        "source_url": NZPM_PERMIT_SOURCE_URL,
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Verified operator in the official NZP&M active petroleum permit "
            "layer for PMP 61528 Puka, PMP 53803 Sidewinder and PMP 60454 "
            "Supplejack. Reviewed 16 Dec 2026."
        ),
    },
    {
        "code": "TARANAKI-VENTURES-NZ",
        "name": "Taranaki Ventures",
        "country": "NZ",
        "website": None,
        "source_url": NZPM_PERMIT_SOURCE_URL,
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Verified operator in the official NZP&M active petroleum permit "
            "layer for PEP 51150 Eltham and PMP 55491 Copper Moki. Reviewed "
            "16 Dec 2026."
        ),
    },
] + REGIONAL_CUSTOMERS

MASTER_RIGS = [
    {
        "code": "ND-DELIVERER",
        "name": "Noble Deliverer",
        "country": "AU",
        "owner": "NOBLE",
        "customer": "WDS",
        "rig_type": "Drillship (DSS21-DPS2)",
        "location": "Australia",
        "water_depth_ft": 10000,
        "website": "https://noblecorp.com/rig/noble-deliverer/",
        "source_url": (
            "https://noblecorp.com/our-investors/reports-filings/"
            "fleet-status-report/"
        ),
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Noble fleet status report (2026): five-well Woodside contract "
            "Q2-27 to Q1-28, valued at US$121m excluding additional services."
        ),
    },
    {
        "code": "TO-EQUINOX",
        "name": "Transocean Equinox",
        "country": "AU",
        "owner": "TRANSOCEAN",
        "customer": None,
        "rig_type": "Semi-submersible (750 ft)",
        "location": "Australia",
        "water_depth_ft": 750,
        "website": "https://www.deepwater.com/our-fleet/our-rigs",
        "source_url": "https://www.deepwater.com/investors/fleet-status-report",
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Transocean fleet status (Nov 2026): Australia; operator "
            "undisclosed Aug-26 to Jan-27; Santos Limited firm Apr-27 to "
            "Jun-27 plus priced options. Customer left blank for the current "
            "undisclosed contract."
        ),
    },
    {
        "code": "TO-SKYROS",
        "name": "Deepwater Skyros",
        "country": "AU",
        "owner": "TRANSOCEAN",
        "customer": None,
        "rig_type": "Drillship",
        "location": "Australia",
        "water_depth_ft": None,
        "website": "https://www.deepwater.com/our-fleet/our-rigs",
        "source_url": "https://www.deepwater.com/investors/fleet-status-report",
        "status": VerificationStatus.VERIFIED,
        "notes": (
            "Transocean fleet status (Nov 2026): Australia; operator "
            "undisclosed; firm Mar-27 to Feb-28, priced options Feb-28 to "
            "Jul-30, 60 days contract preparation."
        ),
    },
    {
        "code": "VAL-107",
        "name": "Valaris 107",
        "country": "AU",
        "owner": "VALARIS",
        "customer": None,
        "rig_type": "Jack-up (KFELS MOD V-B)",
        "location": "Australia",
        "water_depth_ft": None,
        "website": "https://www.valaris.com/",
        "source_url": (
            "https://www.deepwater.com/documents/FleetStatusReport/2026/"
            "Legacy%20VAL/11022026-Fleet-Status-Report_FINAL.pdf"
        ),
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Valaris fleet status (2 Nov 2026): Woodside Nov-25 to Nov-26; "
            "GB Energy Nov-26 to Apr-27; Emperor Energy Apr-27 to May-27; "
            "undisclosed May-27 to Jul-28. Legacy Valaris fleet; confirm the "
            "post-combination contracting entity."
        ),
    },
] + REGIONAL_RIGS

EXISTING_RIG_DETAILS = {
    "NTP-1": {
        "owner": "NOBLE",
        "website": "https://noblecorp.com/our-fleet/",
        "source_url": "https://noblecorp.com/rig-sitemap.xml",
        "status": VerificationStatus.UNVERIFIED,
        "notes": (
            "Not listed in Noble's 2026 rig sitemap. Retained as a sample "
            "record pending authoritative confirmation."
        ),
    },
    "ENS-970": {
        "owner": "ENSIGN",
        "website": "https://www.ensignenergy.com/",
        "source_url": "https://www.ensignenergy.com/",
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Ensign Energy official site was unreachable on 16 Dec 2026; "
            "Australian location and current contract are unconfirmed."
        ),
    },
    "MS-1": {
        "owner": "VALARIS",
        "website": "https://www.valaris.com/",
        "source_url": (
            "https://www.deepwater.com/documents/FleetStatusReport/2026/"
            "Legacy%20VAL/11022026-Fleet-Status-Report_FINAL.pdf"
        ),
        "status": VerificationStatus.VERIFIED,
        "is_active": False,
        "notes": (
            "Valaris fleet status (2 Nov 2026) reports VALARIS MS-1 sold for "
            "recycling. The sample record is retained for historical activity "
            "context; is_active is set to false to reflect the reported "
            "disposal."
        ),
    },
    "NI-1": {
        "owner": "NOBLE",
        "website": "https://noblecorp.com/rig/noble-innovator/",
        "source_url": "https://noblecorp.com/rig/noble-innovator/",
        "status": VerificationStatus.PARTIALLY_VERIFIED,
        "notes": (
            "Noble rig page exists for Noble Innovator, but the November 2026 "
            "fleet status report does not confirm an Australian contract."
        ),
    },
    "AP-2": {
        "owner": None,
        "status": VerificationStatus.UNVERIFIED,
        "notes": (
            "Sample record. No authoritative fleet or ownership source was "
            "found; retained without asserting operational status."
        ),
    },
    "WF-826": {
        "owner": None,
        "status": VerificationStatus.UNVERIFIED,
        "notes": (
            "Sample record. Weatherford is an oilfield service company rather "
            "than a drilling contractor; rig identity is unverified."
        ),
    },
    "NSM-1": {
        "owner": "NOBLE",
        "website": "https://noblecorp.com/our-fleet/",
        "source_url": "https://noblecorp.com/rig-sitemap.xml",
        "status": VerificationStatus.UNVERIFIED,
        "notes": (
            "Not listed in Noble's 2026 rig sitemap. Retained as a sample "
            "record pending authoritative confirmation."
        ),
    },
}


def _set_if_blank(record, field: str, value) -> bool:
    if value is None:
        return False
    current = getattr(record, field)
    if current is None or (isinstance(current, str) and not current.strip()):
        setattr(record, field, value)
        return True
    return False


def _enrich_verification(
    record,
    *,
    status: VerificationStatus,
    website: str | None = None,
    source_url: str | None = None,
    notes: str | None = None,
    verified_at: datetime | None = None,
) -> bool:
    changed = False
    if (
        status != VerificationStatus.UNVERIFIED
        and getattr(record, "verification_status", None)
        == VerificationStatus.UNVERIFIED
    ):
        record.verification_status = status
        changed = True
    if (
        getattr(record, "verification_status", None)
        != VerificationStatus.UNVERIFIED
        and getattr(record, "last_verified_at", None) is None
    ):
        record.last_verified_at = verified_at or VERIFIED_AT
        changed = True
    changed |= _set_if_blank(record, "website", website)
    changed |= _set_if_blank(record, "source_url", source_url)
    changed |= _set_if_blank(record, "notes", notes)
    return changed


def seed_master_data(db: Session) -> bool:
    """Ensure master directories exist without overwriting user edits.

    Runs on every startup and is idempotent. Existing countries, customers,
    rigs, companies and activities are never renamed or deleted. Verified
    fields are only filled when blank, and a record's verification status is
    only raised from UNVERIFIED to a stronger state.
    """

    regions = {region.code: region for region in db.scalars(select(Region))}
    countries = {country.code: country for country in db.scalars(select(Country))}
    changed = False

    for code, name, region_code, iso in COUNTRIES:
        if code in countries:
            continue
        region = regions.get(region_code)
        if region is None:
            continue
        country = Country(
            code=code,
            name=name,
            iso_alpha2=iso,
            region_id=region.id,
        )
        db.add(country)
        countries[code] = country
        changed = True
    db.flush()

    australia = countries.get("AU")
    if australia is None:
        db.rollback()
        return False

    service_types = {
        service_type.code: service_type
        for service_type in db.scalars(select(ServiceType))
    }
    for code, name, group, order in SERVICE_TYPES:
        if code in service_types:
            continue
        service_type = ServiceType(
            code=code,
            name=name,
            group=group,
            sort_order=order,
            description="Internal service taxonomy; company offerings are maintained separately.",
            verification_status=VerificationStatus.UNVERIFIED,
        )
        db.add(service_type)
        service_types[code] = service_type
        changed = True
    db.flush()

    companies = {
        company.code: company
        for company in db.scalars(
            select(ServiceCompany).options(
                selectinload(ServiceCompany.service_types)
            )
        )
    }
    for code, profile in EXISTING_COMPANY_PROFILES.items():
        company = companies.get(code)
        if company is None:
            continue
        changed |= _enrich_verification(
            company,
            status=profile["status"],
            website=profile.get("website"),
            source_url=profile.get("source_url"),
            notes=profile.get("notes"),
        )

    for profile in MASTER_COMPANIES:
        company = companies.get(profile["code"])
        if company is None:
            company = ServiceCompany(
                code=profile["code"],
                name=profile["name"],
                color=profile["color"],
                accent_color=profile["accent_color"],
                text_color="#FFFFFF",
                sort_order=profile["sort_order"],
                hq_country_id=(
                    countries[profile["hq_country"]].id
                    if profile.get("hq_country") in countries
                    else None
                ),
                website=profile["website"],
                source_url=profile["source_url"],
                verification_status=profile["status"],
                last_verified_at=(
                    VERIFIED_AT
                    if profile["status"] != VerificationStatus.UNVERIFIED
                    else None
                ),
                notes=profile["notes"],
                service_types=[
                    service_types[code]
                    for code in profile["services"]
                    if code in service_types
                ],
            )
            db.add(company)
            companies[company.code] = company
            changed = True
        else:
            changed |= _enrich_verification(
                company,
                status=profile["status"],
                website=profile["website"],
                source_url=profile["source_url"],
                notes=profile["notes"],
            )
            if company.hq_country_id is None and profile.get("hq_country") in countries:
                company.hq_country_id = countries[profile["hq_country"]].id
                changed = True

    owners = {
        owner.code: owner
        for owner in db.scalars(select(RigOwner))
    }
    for profile in MASTER_RIG_OWNERS:
        owner = owners.get(profile["code"])
        if owner is None:
            owner = db.scalar(
                select(RigOwner).where(RigOwner.name.ilike(profile["name"]))
            )
        if owner is None:
            owner = RigOwner(
                code=profile["code"],
                name=profile["name"],
                country_id=(
                    countries[profile["country"]].id
                    if profile.get("country") in countries
                    else None
                ),
                website=profile["website"],
                source_url=profile["source_url"],
                verification_status=profile["status"],
                last_verified_at=(
                    profile.get("verified_at", VERIFIED_AT)
                    if profile["status"] != VerificationStatus.UNVERIFIED
                    else None
                ),
                notes=profile["notes"],
            )
            db.add(owner)
            owners[owner.code] = owner
            changed = True
        else:
            changed |= _enrich_verification(
                owner,
                status=profile["status"],
                website=profile["website"],
                source_url=profile["source_url"],
                notes=profile["notes"],
                verified_at=profile.get("verified_at"),
            )
    db.flush()

    customers = {
        customer.code: customer
        for customer in db.scalars(select(Customer))
    }
    for code, profile in EXISTING_CUSTOMER_PROFILES.items():
        customer = customers.get(code)
        if customer is None:
            continue
        changed |= _enrich_verification(
            customer,
            status=profile["status"],
            website=profile.get("website"),
            source_url=profile.get("source_url"),
            notes=profile.get("notes"),
        )

    for profile in MASTER_CUSTOMERS:
        customer = customers.get(profile["code"])
        if customer is None:
            customer = db.scalar(
                select(Customer).where(Customer.name.ilike(profile["name"]))
            )
        if customer is None:
            customer = Customer(
                code=profile["code"],
                name=profile["name"],
                country_id=countries[profile["country"]].id,
                website=profile["website"],
                source_url=profile["source_url"],
                verification_status=profile["status"],
                last_verified_at=(
                    profile.get("verified_at", VERIFIED_AT)
                    if profile["status"] != VerificationStatus.UNVERIFIED
                    else None
                ),
                notes=profile["notes"],
            )
            db.add(customer)
            customers[customer.code] = customer
            changed = True
        else:
            changed |= _enrich_verification(
                customer,
                status=profile["status"],
                website=profile["website"],
                source_url=profile["source_url"],
                notes=profile["notes"],
                verified_at=profile.get("verified_at"),
            )
    db.flush()

    current_country = countries

    def ensure_rig(definition: dict) -> bool:
        country = current_country.get(definition["country"], australia)
        rig = db.scalar(select(Rig).where(Rig.code == definition["code"]))
        if rig is None:
            rig = db.scalar(
                select(Rig).where(
                    Rig.name.ilike(definition["name"]),
                    Rig.country_id == country.id,
                )
            )
        owner = owners.get(definition.get("owner") or "")
        customer = customers.get(definition.get("customer") or "")
        if rig is None:
            rig = Rig(
                code=definition["code"],
                name=definition["name"],
                country_id=country.id,
                customer_id=customer.id if customer else None,
                rig_owner_id=owner.id if owner else None,
                rig_type=definition.get("rig_type"),
                location=definition.get("location"),
                water_depth_ft=definition.get("water_depth_ft"),
                website=definition.get("website"),
                source_url=definition.get("source_url"),
                verification_status=definition["status"],
                last_verified_at=(
                    definition.get("verified_at", VERIFIED_AT)
                    if definition["status"] != VerificationStatus.UNVERIFIED
                    else None
                ),
                notes=definition.get("notes"),
            )
            db.add(rig)
            return True

        rig_changed = False
        if rig.rig_owner_id is None and owner is not None:
            rig.rig_owner_id = owner.id
            rig_changed = True
        if rig.customer_id is None and customer is not None:
            rig.customer_id = customer.id
            rig_changed = True
        for field in ("rig_type", "location", "water_depth_ft"):
            if getattr(rig, field) is None and definition.get(field) is not None:
                setattr(rig, field, definition[field])
                rig_changed = True
        rig_changed |= _enrich_verification(
            rig,
            status=definition["status"],
            website=definition.get("website"),
            source_url=definition.get("source_url"),
            notes=definition.get("notes"),
            verified_at=definition.get("verified_at"),
        )
        return rig_changed

    for definition in MASTER_RIGS:
        changed |= ensure_rig(definition)

    for code, details in EXISTING_RIG_DETAILS.items():
        definition = {
            "code": code,
            "name": "",
            "country": "AU",
            "owner": details.get("owner"),
            "customer": None,
            "status": details["status"],
            "website": details.get("website"),
            "source_url": details.get("source_url"),
            "notes": details.get("notes"),
        }
        rig = db.scalar(select(Rig).where(Rig.code == code))
        if rig is None:
            continue
        owner = owners.get(details.get("owner") or "")
        rig_changed = False
        if rig.rig_owner_id is None and owner is not None:
            rig.rig_owner_id = owner.id
            rig_changed = True
        if "is_active" in details and rig.is_active != details["is_active"]:
            rig.is_active = details["is_active"]
            rig_changed = True
        rig_changed |= _enrich_verification(
            rig,
            status=details["status"],
            website=details.get("website"),
            source_url=details.get("source_url"),
            notes=details.get("notes"),
        )
        changed |= rig_changed

    # Every existing activity keeps its primary company in the new association.
    activities = db.scalars(
        select(ActivityWindow).options(
            selectinload(ActivityWindow.service_companies),
            selectinload(ActivityWindow.service_company),
        )
    ).all()
    for activity in activities:
        if activity.service_company is None:
            continue
        member_ids = {company.id for company in activity.service_companies}
        if activity.service_company.id not in member_ids:
            activity.service_companies.append(activity.service_company)
            changed = True

    if changed:
        db.commit()
    return changed
