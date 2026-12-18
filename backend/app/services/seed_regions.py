"""Regional master data: Middle East, Asia and South-East Asia.

Directory and rig coverage for 18 added countries (Saudi Arabia, Qatar, Kuwait,
Oman, Bahrain, Iraq, Iran, India, Pakistan, Bangladesh, China, Japan, Myanmar,
Malaysia, Thailand, Vietnam, Brunei and the Philippines), building on the
existing UAE and Indonesia records.

All records were reviewed on 18 Dec 2026 against public company websites:

* ``VERIFIED`` - official company website reachable (HTTP 200) during
  automated checks, or rig attributes stated on the cited official fleet page.
* ``PARTIALLY_VERIFIED`` - official site blocked (HTTP 403/5xx), timed out or
  was unreachable, or a record attribute (current location, contract,
  subsidiary identity) was not confirmed from the cited page. The gap is
  stated in ``notes``; unconfirmed values are left blank rather than guessed.

No activity windows, projects or day-rates are created from this data.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.enums import VerificationStatus

REVIEWED = "Reviewed 18 Dec 2026."
REGIONAL_VERIFIED_AT = datetime(2026, 12, 18, tzinfo=timezone.utc)

V = VerificationStatus.VERIFIED
P = VerificationStatus.PARTIALLY_VERIFIED

SHELF_WEBSITE = "https://www.shelfdrilling.com/"
SHELF_FLEET_URL = "https://www.shelfdrilling.com/our-fleet/"
PV_DRILLING_WEBSITE = "https://www.pvdrilling.com.vn/"
BORR_WEBSITE = "https://www.borrdrilling.com/"
BORR_FLEET_URL = "https://www.borrdrilling.com/our-fleet/"
ABAN_WEBSITE = "https://www.abanoffshore.com/"
ABAN_FLEET_URL = "https://www.abanoffshore.com/our-fleet/"
JDC_WEBSITE = "https://www.jdc.co.jp/en/"
JDC_FLEET_URL = "https://www.jdc.co.jp/en/ourfleet"
APEXINDO_WEBSITE = "https://www.apexindo.com/"
APEXINDO_OFFSHORE_URL = "https://www.apexindo.com/about/offshore-fleet/"
APEXINDO_ONSHORE_URL = "https://www.apexindo.com/about/onshore-fleet/"


def _operator(
    code: str,
    name: str,
    country: str,
    website: str | None,
    status: VerificationStatus = V,
    *,
    gap: str | None = None,
    source_url: str | None = None,
) -> dict:
    if status == V:
        notes = (
            "Official company website reachable (HTTP 200) during automated "
            f"checks. {REVIEWED}"
        )
    else:
        notes = (
            f"{gap} Identity retained from public company references; "
            f"unconfirmed attributes are not asserted. {REVIEWED}"
        )
    return {
        "code": code,
        "name": name,
        "country": country,
        "website": website,
        "source_url": source_url if source_url is not None else website,
        "status": status,
        "notes": notes,
        "verified_at": REGIONAL_VERIFIED_AT,
    }


def _contractor(
    code: str,
    name: str,
    country: str | None,
    website: str | None,
    status: VerificationStatus = V,
    *,
    gap: str | None = None,
    source_url: str | None = None,
    extra: str | None = None,
) -> dict:
    if status == V:
        notes = (
            "Official company website reachable (HTTP 200) during automated checks."
        )
    else:
        notes = (
            f"{gap} Identity retained from public company references; "
            "unconfirmed attributes are not asserted."
        )
    if extra:
        notes = f"{notes} {extra}"
    return {
        "code": code,
        "name": name,
        "country": country,
        "website": website,
        "source_url": source_url if source_url is not None else website,
        "status": status,
        "notes": f"{notes} {REVIEWED}",
        "verified_at": REGIONAL_VERIFIED_AT,
    }


def _rig(
    code: str,
    name: str,
    country: str,
    owner: str,
    rig_type: str,
    status: VerificationStatus,
    *,
    customer: str | None = None,
    location: str | None = None,
    water_depth_ft: int | None = None,
    website: str | None = None,
    source_url: str | None = None,
    notes: str,
) -> dict:
    return {
        "code": code,
        "name": name,
        "country": country,
        "owner": owner,
        "customer": customer,
        "rig_type": rig_type,
        "location": location,
        "water_depth_ft": water_depth_ft,
        "website": website,
        "source_url": source_url,
        "status": status,
        "notes": f"{notes} {REVIEWED}",
        "verified_at": REGIONAL_VERIFIED_AT,
    }


# ---------------------------------------------------------------------------
# Operators / customers (42 records across 18 added countries)
# ---------------------------------------------------------------------------

REGIONAL_CUSTOMERS = [
    # Middle East
    _operator(
        "ARAMCO",
        "Saudi Aramco",
        "SA",
        "https://www.aramco.com/",
        P,
        gap="Official website timed out during automated checks; website and current operations unconfirmed.",
    ),
    _operator(
        "ADNOC",
        "Abu Dhabi National Oil Company (ADNOC)",
        "AE",
        "https://www.adnoc.ae/",
    ),
    _operator("DRAGON-OIL", "Dragon Oil", "AE", "https://www.dragonoil.com/"),
    _operator(
        "DUBAI-PETRO",
        "Dubai Petroleum Establishment",
        "AE",
        "https://www.dubaipetroleum.ae/",
    ),
    _operator(
        "MUBADALA-ENERGY",
        "Mubadala Energy",
        "AE",
        "https://www.mubadalaenergy.com/",
    ),
    _operator(
        "QATARENERGY",
        "QatarEnergy",
        "QA",
        "https://www.qatarenergy.qa/",
    ),
    _operator(
        "NOC-QA",
        "North Oil Company (Qatar)",
        "QA",
        "https://www.noc.qa/",
    ),
    _operator("KOC", "Kuwait Oil Company", "KW", "https://www.kockw.com/"),
    _operator(
        "PDO",
        "Petroleum Development Oman",
        "OM",
        "https://www.pdo.co.om/",
    ),
    _operator(
        "OQEP",
        "OQ Exploration and Production",
        "OM",
        "https://oq.com/en",
        P,
        gap=(
            "OQ group website reachable (HTTP 200), but OQEP-specific "
            "identity and current operations are not confirmed on the "
            "reviewed page."
        ),
    ),
    _operator(
        "OXY-OMAN",
        "Oxy Oman",
        "OM",
        "https://www.oxy.com/",
        P,
        gap=(
            "Occidental corporate website reachable (HTTP 200), but "
            "Oman-specific operations are not confirmed on the reviewed page."
        ),
    ),
    _operator(
        "BAPCO-ENERGIES",
        "Bapco Energies",
        "BH",
        "https://www.bapcoenergies.com/",
    ),
    _operator(
        "TATWEER",
        "Tatweer Petroleum",
        "BH",
        None,
        P,
        gap=(
            "Official website did not resolve during automated checks; no "
            "website URL is asserted."
        ),
    ),
    _operator(
        "BOC",
        "Basra Oil Company",
        "IQ",
        None,
        P,
        gap=(
            "Iraq Ministry of Oil website returned HTTP 403 and the BOC "
            "domain did not resolve during automated checks; website and "
            "current operations unconfirmed."
        ),
        source_url="https://www.oil.gov.iq/",
    ),
    _operator(
        "NIOC",
        "National Iranian Oil Company",
        "IR",
        "https://www.nioc.ir/",
    ),
    # South Asia
    _operator(
        "ONGC",
        "Oil and Natural Gas Corporation (ONGC)",
        "IN",
        "https://www.ongcindia.com/",
    ),
    _operator(
        "OIL-INDIA",
        "Oil India Limited",
        "IN",
        "https://www.oil-india.com/",
    ),
    _operator("RIL", "Reliance Industries", "IN", "https://www.ril.com/"),
    _operator(
        "CAIRN",
        "Cairn Oil & Gas",
        "IN",
        "https://www.cairnindia.com/",
    ),
    _operator(
        "OGDCL",
        "Oil and Gas Development Company (OGDCL)",
        "PK",
        "https://www.ogdcl.com/",
        P,
        gap="Official website returned HTTP 403 to automated checks.",
    ),
    _operator(
        "PPL",
        "Pakistan Petroleum Limited",
        "PK",
        "https://www.ppl.com.pk/",
        P,
        gap="Official website returned HTTP 403 to automated checks.",
    ),
    _operator(
        "MARI",
        "Mari Energies",
        "PK",
        "https://www.marienergies.com/",
    ),
    _operator(
        "POL",
        "Pakistan Oilfields Limited",
        "PK",
        "https://www.pakoil.com/",
        P,
        gap="Official website returned HTTP 403 to automated checks.",
    ),
    _operator(
        "PETROBANGLA",
        "Petrobangla",
        "BD",
        "https://www.petrobangla.org.bd/",
    ),
    _operator(
        "BAPEX",
        "Bangladesh Petroleum Exploration and Production Company (BAPEX)",
        "BD",
        "https://bapex.com.bd/",
    ),
    # East Asia
    _operator(
        "CNPC",
        "China National Petroleum Corporation (CNPC)",
        "CN",
        "https://www.cnpc.com.cn/en/",
    ),
    _operator(
        "CNOOC",
        "China National Offshore Oil Corporation (CNOOC)",
        "CN",
        "https://www.cnooc.com.cn/",
    ),
    _operator(
        "SINOPEC",
        "China Petroleum & Chemical Corporation (Sinopec)",
        "CN",
        "https://www.sinopec.com/",
        P,
        gap="Official website was unreachable during automated checks.",
    ),
    _operator(
        "INPEX-JP",
        "INPEX",
        "JP",
        "https://www.inpex.co.jp/english/",
    ),
    _operator(
        "JAPEX",
        "Japan Petroleum Exploration (JAPEX)",
        "JP",
        "https://www.japex.co.jp/en/",
    ),
    _operator(
        "MOGE",
        "Myanmar Oil and Gas Enterprise (MOGE)",
        "MM",
        "https://www.moge.gov.mm/",
        P,
        gap="Official website returned HTTP 521 during automated checks.",
    ),
    # South-East Asia
    _operator("PETRONAS", "Petronas", "MY", "https://www.petronas.com/"),
    _operator("PERTAMINA", "Pertamina", "ID", "https://www.pertamina.com/"),
    _operator(
        "PHE",
        "Pertamina Hulu Energi",
        "ID",
        "https://phe.pertamina.com/",
    ),
    _operator(
        "MEDCO",
        "Medco Energi",
        "ID",
        "https://www.medcoenergi.com/",
    ),
    _operator(
        "PTTEP",
        "PTT Exploration and Production Public Company Limited (PTTEP)",
        "TH",
        "https://www.pttep.com/en/",
    ),
    _operator("PVN", "PetroVietnam", "VN", "https://www.pvn.vn/"),
    _operator(
        "VIETSOVPETRO",
        "Vietsovpetro",
        "VN",
        None,
        P,
        gap=(
            "Official website domain did not resolve during automated checks; "
            "no website URL is asserted."
        ),
    ),
    _operator(
        "CLJOC",
        "Cuu Long Joint Operating Company (CLJOC)",
        "VN",
        None,
        P,
        gap=(
            "Official website could not be resolved during automated checks; "
            "website and current operations unconfirmed."
        ),
    ),
    _operator(
        "BSP",
        "Brunei Shell Petroleum",
        "BN",
        "https://www.bsp.com.bn/",
    ),
    _operator(
        "PNOC-EC",
        "PNOC Exploration Corporation",
        "PH",
        "https://www.pnoc-ec.com.ph/",
    ),
    _operator(
        "PRIME-ENERGY",
        "Prime Energy Resources Development",
        "PH",
        "https://www.primeenergy.com.ph/",
    ),
]


# ---------------------------------------------------------------------------
# Rig contractors / rig owners (23 records across the new countries)
# ---------------------------------------------------------------------------

REGIONAL_RIG_OWNERS = [
    # Middle East
    _contractor(
        "ADNOC-DRILLING",
        "ADNOC Drilling",
        "AE",
        "https://www.adnocdrilling.ae/",
        V,
        extra=(
            "Official site describes the company as the largest national "
            "drilling company in the Middle East by rig fleet size, with "
            "over 140 onshore, offshore and island rigs; individual rig "
            "names are not listed on the reviewed page, so no rigs are seeded."
        ),
    ),
    _contractor(
        "ARABIAN-DRILLING",
        "Arabian Drilling Company",
        "SA",
        "https://www.arabiandrilling.com/",
        P,
        gap="Official website was unreachable during automated checks.",
        extra="Fleet and rig names could not be extracted.",
    ),
    _contractor(
        "ARO-DRILLING",
        "ARO Drilling",
        "SA",
        "https://www.arodrilling.com/",
        V,
        source_url="https://www.arodrilling.com/fleet/",
        extra=(
            "Fleet page exists, but rig listings are loaded dynamically and "
            "were not captured on 18 Dec 2026; no rigs are seeded."
        ),
    ),
    _contractor(
        "GDI",
        "Gulf Drilling International",
        "QA",
        "https://www.gdi.com.qa/",
        P,
        gap="Official website returned HTTP 502 during automated checks.",
    ),
    _contractor(
        "KDC",
        "Kuwait Drilling Company",
        "KW",
        "https://www.kuwaitdrilling.com/",
        P,
        gap=(
            "kuwaitdrilling.com redirects to drillequip.com (HTTP 200); the "
            "redirect target's identity as KDC's official website was not "
            "independently confirmed."
        ),
    ),
    _contractor(
        "ABRAJ",
        "Abraj Energy Services",
        "OM",
        "https://www.abrajenergy.com/",
        V,
        extra=(
            "Official site references Oman rig fleets; individual rig names "
            "are not listed on the reviewed page, so no rigs are seeded."
        ),
    ),
    _contractor(
        "MB-PETROLEUM",
        "MB Petroleum Services",
        "OM",
        "https://www.mbpetroleum.com/",
        P,
        gap="Official website did not resolve during automated checks.",
    ),
    _contractor(
        "IDC",
        "Iraq Drilling Company",
        "IQ",
        None,
        P,
        gap=(
            "Official website and Iraq Ministry of Oil site were unavailable "
            "to automated checks (HTTP 403 on oil.gov.iq); website unconfirmed."
        ),
        source_url="https://www.oil.gov.iq/",
    ),
    _contractor(
        "NIDC",
        "National Iranian Drilling Company",
        "IR",
        "https://www.nidc.ir/",
        P,
        gap="Official website was unreachable during automated checks.",
    ),
    _contractor(
        "SHELF",
        "Shelf Drilling",
        "AE",
        SHELF_WEBSITE,
        V,
        source_url=SHELF_FLEET_URL,
        extra=(
            "Official fleet page reviewed 18 Dec 2026 lists 35 jack-up rigs "
            "with location, customer, design and max water depth. Dubai is "
            "listed as headquarters in the fleet page footer."
        ),
    ),
    _contractor(
        "BORR",
        "Borr Drilling",
        None,
        BORR_WEBSITE,
        V,
        source_url=BORR_FLEET_URL,
        extra=(
            "Global jack-up contractor; headquarters country not asserted "
            "here. Fleet specification table reviewed 18 Dec 2026."
        ),
    ),
    _contractor(
        "ADES",
        "ADES Holding",
        "SA",
        "https://www.adesholding.com/",
        V,
        extra=(
            "Official website reachable; fleet rig listing was not captured "
            "on 18 Dec 2026, so no rigs are seeded."
        ),
    ),
    # East Asia
    _contractor(
        "COSL",
        "China Oilfield Services Limited (COSL)",
        "CN",
        "https://www.cosl.com.cn/",
        V,
        extra=(
            "Official website reachable; fleet listing page was not found at "
            "the reviewed paths, so no rigs are seeded."
        ),
    ),
    _contractor(
        "SSC",
        "Sinopec Oilfield Service Corporation",
        "CN",
        "https://ssc.sinopec.com/",
        P,
        gap="Official website was unreachable during automated checks.",
    ),
    _contractor(
        "CNPC-BOHAI",
        "CNPC Bohai Drilling Engineering Company",
        "CN",
        "https://bhd.cnpc.com.cn/",
        P,
        gap="Official website returned HTTP 504 during automated checks.",
    ),
    _contractor(
        "GWDC",
        "CNPC Great Wall Drilling Company",
        "CN",
        "https://gwdc.cnpc.com.cn/",
        P,
        gap="Official website returned HTTP 504 during automated checks.",
    ),
    # South Asia
    _contractor(
        "JINDAL",
        "Jindal Drilling & Industries",
        "IN",
        "https://www.jindaldrilling.com/",
        V,
        extra=(
            "Official website reachable; fleet page content is loaded "
            "dynamically, so individual rig names were not captured and no "
            "rigs are seeded."
        ),
    ),
    _contractor(
        "ABAN",
        "Aban Offshore",
        "IN",
        ABAN_WEBSITE,
        V,
        source_url=ABAN_FLEET_URL,
        extra=(
            "Official fleet page reviewed 18 Dec 2026 distinguishes owned "
            "jack-ups (ABAN II, III, IV, VIII) from operated units; only "
            "owned jack-ups are seeded as rigs."
        ),
    ),
    _contractor(
        "JDC",
        "Japan Drilling Co., Ltd. (JDC)",
        "JP",
        JDC_WEBSITE,
        V,
        source_url=JDC_FLEET_URL,
        extra=(
            "Official fleet page reviewed 18 Dec 2026 lists HAKURYU-10, "
            "HAKURYU-11, HAKURYU-14 and CHIKYU. The three HAKURYU jack-ups "
            "are seeded; CHIKYU (deep-sea drilling vessel) is excluded from "
            "this oil and gas rig increment."
        ),
    ),
    # South-East Asia
    _contractor(
        "VELESTO",
        "Velesto Energy Berhad",
        "MY",
        "https://www.velesto.com/",
        V,
        extra=(
            "Official site states Velesto owns and operates six premium "
            "jack-up rigs; individual rig names were not present in the "
            "reviewed page markup, so no rigs are seeded."
        ),
    ),
    _contractor(
        "VANTRIS",
        "Vantris Energy Berhad (Sapura Energy)",
        "MY",
        "https://vantrisenergy.com/",
        V,
        source_url="https://vantrisenergy.com/services/drilling/",
        extra=(
            "Formerly Sapura Energy; official drilling page describes "
            "tender-assist and semi-tender rig capabilities. Individual rig "
            "names were not listed, so no rigs are seeded."
        ),
    ),
    _contractor(
        "APEXINDO",
        "Apexindo Pratama Duta",
        "ID",
        APEXINDO_WEBSITE,
        V,
        extra=(
            "Official offshore and onshore fleet pages reviewed 18 Dec 2026 "
            "list four offshore units and five land rigs."
        ),
    ),
    _contractor(
        "PV-DRILLING",
        "PV Drilling",
        "VN",
        PV_DRILLING_WEBSITE,
        V,
        source_url=PV_DRILLING_WEBSITE,
        extra=(
            "Official homepage fleet list reviewed 18 Dec 2026 lists eight "
            "offshore rigs/units plus one hydraulic workover unit."
        ),
    ),
]


# ---------------------------------------------------------------------------
# Rigs (46 records from official contractor fleet listings)
# ---------------------------------------------------------------------------

_SHELF_RIGS = [
    # India - ONGC
    ("SD-CE-THORNTON", "C.E. Thornton", "IN", "India", "MLT 53-SC", 300, "ONGC", "ONGC", None),
    ("SD-COMPACT-DRILLER", "Compact Driller", "IN", "India", "MLT 116C", 300, "ONGC", "ONGC", None),
    ("SD-FG-MCCLINTOCK", "F.G. McClintock", "IN", "India", "MLT 53-SC", 300, "ONGC", "ONGC", None),
    ("SD-JT-ANGEL", "J. T. Angel", "IN", "India", "F&G L780 Mod II", 300, "ONGC", "ONGC", None),
    ("SD-KEY-SINGAPORE", "Key Singapore", "IN", "India", "MLT 116C", 350, "ONGC", "ONGC", None),
    ("SD-RON-TAPPMEYER", "Ron Tappmeyer", "IN", "India", "MLT 116C", 300, "ONGC", "ONGC", None),
    ("SD-PARAMESWARA", "Parameswara", "IN", "India", "BMC 300 IC", None, None, None, None),
    ("SD-TRIDENT-II", "Trident II", "IN", "India", "MLT 84-SC Modified", 300, "ONGC", "ONGC", None),
    ("SD-TRIDENT-XII", "Trident XII", "IN", "India", "BMC 300 IC", None, None, None, None),
    # Saudi Arabia - Saudi Aramco
    ("SD-HARVEY-WARD", "Harvey H. Ward", "SA", "Saudi Arabia", "F&G L780 Mod II", 300, "ARAMCO", "Saudi Aramco", None),
    ("SD-HIGH-ISLAND-IV", "High Island IV", "SA", "Saudi Arabia", "MLT 82-SD-C", 270, "ARAMCO", "Saudi Aramco", None),
    ("SD-HIGH-ISLAND-IX", "High Island IX", "SA", "Saudi Arabia", "MLT 82-SD-C", 250, "ARAMCO", "Saudi Aramco", None),
    ("SD-HIGH-ISLAND-V", "High Island V", "SA", "Saudi Arabia", "MLT 82-SD-C", 270, "ARAMCO", "Saudi Aramco", None),
    # Thailand
    ("SD-CHAOPHRAYA", "Shelf Drilling Chaophraya", "TH", "Thailand", "LeTourneau Super 116 E", 350, None, "Chevron", None),
    ("SD-KRATHONG", "Shelf Drilling Krathong", "TH", "Thailand", "LeTourneau Super 116 E", 350, None, "Chevron", None),
    # Vietnam
    ("SD-ENTERPRISE", "Shelf Drilling Enterprise", "VN", "Vietnam", "Baker Marine Pacific 375", 375, None, None, None),
    ("SD-PERSEVERANCE", "Shelf Drilling Perseverance", "VN", "Vietnam", "F&G JU-2000E", 400, None, "PVEP POC", None),
    # Qatar
    ("SD-ODYSSEY", "Shelf Drilling Odyssey", "QA", "Qatar", "F&G JU-3000N", 400, None, "QatarEnergy LNG", "different legal entity from the QatarEnergy customer record"),
]


def _shelf_rig(
    code: str,
    name: str,
    country: str,
    location: str,
    design: str,
    water_depth_ft: int | None,
    customer: str | None,
    listed_customer: str | None,
    customer_note: str | None,
) -> dict:
    if customer:
        customer_phrase = f"customer {listed_customer}"
    elif listed_customer:
        note = customer_note or "no matching customer record in the directory"
        customer_phrase = (
            f"customer listed as {listed_customer} ({note}, so left blank)"
        )
    else:
        customer_phrase = "customer not listed"
    depth_phrase = (
        f"max water depth {water_depth_ft} ft"
        if water_depth_ft is not None
        else "max water depth not listed"
    )
    notes = (
        "Official Shelf Drilling fleet page lists location "
        f"{location}, {customer_phrase}, design {design} and {depth_phrase}."
    )
    return _rig(
        code=code,
        name=name,
        country=country,
        owner="SHELF",
        rig_type=f"Jack-up ({design})",
        status=V,
        customer=customer,
        location=location,
        water_depth_ft=water_depth_ft,
        website=SHELF_WEBSITE,
        source_url=SHELF_FLEET_URL,
        notes=notes,
    )


def _pv_rig(code: str, name: str, rig_type: str) -> dict:
    return _rig(
        code=code,
        name=name,
        country="VN",
        owner="PV-DRILLING",
        rig_type=rig_type,
        status=P,
        location="Vietnam",
        website=PV_DRILLING_WEBSITE,
        source_url=PV_DRILLING_WEBSITE,
        notes=(
            "Official PV Drilling homepage fleet list includes this unit "
            f"({rig_type}). Current assignment, contract and water-depth "
            "rating are not stated on the reviewed page; country reflects "
            "the owner's home market."
        ),
    )


def _borr_rig(
    code: str,
    name: str,
    rig_type: str,
    water_depth_ft: int,
    design: str,
    year_built: int,
) -> dict:
    return _rig(
        code=code,
        name=name,
        country="SA",
        owner="BORR",
        rig_type=rig_type,
        status=P,
        location="Saudi Arabia",
        water_depth_ft=water_depth_ft,
        website=BORR_WEBSITE,
        source_url=BORR_FLEET_URL,
        notes=(
            f"Official Borr fleet table lists {name} ({design}, built "
            f"{year_built}, {water_depth_ft} ft water depth). The fleet "
            "page's region selector does not tie individual rigs to a "
            "location, so current assignment and contract are unconfirmed; "
            "Saudi Arabia is used as the country of this rig series."
        ),
    )


def _aban_rig(code: str, name: str, rig_type: str, water_depth_ft: int | None) -> dict:
    depth_note = (
        f" The fleet page states water depth up to {water_depth_ft} ft."
        if water_depth_ft is not None
        else ""
    )
    return _rig(
        code=code,
        name=name,
        country="IN",
        owner="ABAN",
        rig_type=rig_type,
        status=P,
        location="India",
        water_depth_ft=water_depth_ft,
        website=ABAN_WEBSITE,
        source_url=ABAN_FLEET_URL,
        notes=(
            f"Official Aban Offshore fleet page lists {name} under owned "
            f"jack-up rigs ({rig_type}).{depth_note} Current operating "
            "location and contract are not stated on the fleet page; "
            "country reflects the owner's home market."
        ),
    )


def _jdc_rig(code: str, name: str, water_depth_ft: int) -> dict:
    return _rig(
        code=code,
        name=name,
        country="JP",
        owner="JDC",
        rig_type="Jack-up",
        status=P,
        location="Japan",
        water_depth_ft=water_depth_ft,
        website=JDC_WEBSITE,
        source_url=JDC_FLEET_URL,
        notes=(
            f"Official JDC fleet page lists {name} as a jack-up with max "
            f"operating water depth {water_depth_ft} ft. Current assignment "
            "and contract are not stated; country reflects the owner's "
            "home market."
        ),
    )


def _apex_offshore(
    code: str,
    name: str,
    rig_type: str,
    water_depth_ft: int,
    depth_range: str,
) -> dict:
    return _rig(
        code=code,
        name=name,
        country="ID",
        owner="APEXINDO",
        rig_type=rig_type,
        status=P,
        location="Indonesia",
        water_depth_ft=water_depth_ft,
        website=APEXINDO_WEBSITE,
        source_url=APEXINDO_OFFSHORE_URL,
        notes=(
            f"Official Apexindo offshore fleet page lists {name} as a "
            f"{rig_type.lower()} with water depth {depth_range} and rated "
            "drill depth 25,000 ft. Current operating location and contract "
            "are not stated; country reflects the owner's home market."
        ),
    )


def _apex_onshore(code: str, name: str, drill_depth: str, drawworks: str) -> dict:
    return _rig(
        code=code,
        name=name,
        country="ID",
        owner="APEXINDO",
        rig_type="Land rig",
        status=P,
        location="Indonesia",
        website=APEXINDO_WEBSITE,
        source_url=APEXINDO_ONSHORE_URL,
        notes=(
            f"Official Apexindo onshore fleet page lists {name} with rated "
            f"drill depth {drill_depth} and drawworks {drawworks}. Current "
            "operating location and contract are not stated; country "
            "reflects the owner's home market."
        ),
    )


REGIONAL_RIGS = [
    # PV Drilling (Vietnam) - official homepage fleet list
    _pv_rig("PVD-I", "PV DRILLING I", "Jack-up"),
    _pv_rig("PVD-II", "PV DRILLING II", "Jack-up"),
    _pv_rig("PVD-III", "PV DRILLING III", "Jack-up"),
    _pv_rig("PVD-V", "PV DRILLING V", "Tender Assist Drilling (TAD) rig"),
    _pv_rig("PVD-VI", "PV DRILLING VI", "Jack-up"),
    _pv_rig("PVD-VIII", "PV DRILLING VIII", "Jack-up"),
    _pv_rig("PVD-IX", "PV DRILLING IX", "Jack-up"),
    _pv_rig("PVD-X", "PV DRILLING X", "Jack-up"),
    _pv_rig("PVD-HWU", "PV DRILLING HWU", "Hydraulic Workover Unit (HWU)"),
    # Borr Drilling - official fleet specification table
    _borr_rig(
        "BORR-ARABIA-I",
        "Arabia I",
        "Jack-up (KFELS B Class)",
        400,
        "KFELS B Class",
        2020,
    ),
    _borr_rig(
        "BORR-ARABIA-II",
        "Arabia II",
        "Jack-up (KFELS B Class)",
        400,
        "KFELS B Class",
        2019,
    ),
    _borr_rig(
        "BORR-ARABIA-III",
        "Arabia III",
        "Jack-up (KFELS Super A Class)",
        400,
        "KFELS Super A Class",
        2013,
    ),
    # Shelf Drilling - official fleet page (ME, South Asia, SE Asia)
    *[
        _shelf_rig(*row)
        for row in _SHELF_RIGS
    ],
    # Aban Offshore - owned jack-ups only
    _aban_rig(
        "ABAN-II",
        "ABAN II",
        "Jack-up (3-leg mat-supported)",
        None,
    ),
    _aban_rig(
        "ABAN-III",
        "ABAN III",
        "Jack-up (independent-leg cantilever)",
        None,
    ),
    _aban_rig(
        "ABAN-IV",
        "ABAN IV",
        "Jack-up (independent-leg cantilever)",
        None,
    ),
    _aban_rig(
        "ABAN-VIII",
        "ABAN VIII",
        "Jack-up (IC type)",
        375,
    ),
    # JDC - official fleet page
    _jdc_rig("JDC-HAKURYU-10", "HAKURYU-10", 375),
    _jdc_rig("JDC-HAKURYU-11", "HAKURYU-11", 425),
    _jdc_rig("JDC-HAKURYU-14", "HAKURYU-14", 400),
    # Apexindo - official offshore and onshore fleet pages
    _apex_offshore("APEX-MAERA", "Maera", "Submersible swamp barge", 25, "7 to 25 ft"),
    _apex_offshore("APEX-RAISIS", "Raisis", "Submersible swamp barge", 20, "7 to 20 ft"),
    _apex_offshore("APEX-YANI", "Yani", "Submersible swamp barge", 25, "8 to 25 ft"),
    _apex_offshore("APEX-TASHA", "Tasha", "Jack-up", 400, "400 ft"),
    _apex_onshore("APEX-RIG-2", "RIG 2", "12,000 ft", "1,500 HP"),
    _apex_onshore("APEX-RIG-4", "RIG 4", "15,000 ft", "1,500 HP"),
    _apex_onshore("APEX-RIG-5", "RIG 5", "20,000 ft", "2,000 HP"),
    _apex_onshore("APEX-RIG-9", "RIG 9", "20,000 ft", "2,000 HP"),
    _apex_onshore("APEX-RIG-10", "RIG 10", "20,000 ft", "2,000 HP"),
]
