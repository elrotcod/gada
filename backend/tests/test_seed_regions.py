"""Tests for the Middle East, Asia and South-East Asia regional seed."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.enums import VerificationStatus
from app.models import (
    ActivityWindow,
    Base,
    Country,
    Customer,
    Project,
    Region,
    Rig,
    RigOwner,
    ServiceCompany,
    ServiceType,
)
from app.services.seed import seed_if_empty, seed_master_data
from app.services.seed_regions import (
    REGIONAL_CUSTOMERS,
    REGIONAL_RIG_OWNERS,
    REGIONAL_RIGS,
    REGIONAL_VERIFIED_AT,
)

LEGACY_COUNTRIES = {
    "AU": "OC",
    "NZ": "OC",
    "ID": "AS",
    "AE": "ME",
    "US": "NA",
    "GB": "EU",
    "BR": "SA",
}

REGIONAL_COUNTRY_REGIONS = {
    "SA": "ME",
    "QA": "ME",
    "KW": "ME",
    "OM": "ME",
    "BH": "ME",
    "IQ": "ME",
    "IR": "ME",
    "IN": "AS",
    "PK": "AS",
    "BD": "AS",
    "CN": "AS",
    "JP": "AS",
    "MM": "AS",
    "MY": "AS",
    "TH": "AS",
    "VN": "AS",
    "BN": "AS",
    "PH": "AS",
}

REGIONAL_STATUS_COUNTS = {
    Customer: {
        VerificationStatus.VERIFIED: 30,
        VerificationStatus.PARTIALLY_VERIFIED: 12,
    },
    RigOwner: {
        VerificationStatus.VERIFIED: 14,
        VerificationStatus.PARTIALLY_VERIFIED: 9,
    },
    Rig: {
        VerificationStatus.VERIFIED: 18,
        VerificationStatus.PARTIALLY_VERIFIED: 28,
    },
}

RIGS_BY_OWNER = {
    "SHELF": 18,
    "PV-DRILLING": 9,
    "APEXINDO": 9,
    "ABAN": 4,
    "BORR": 3,
    "JDC": 3,
}


@pytest.fixture()
def isolated_db(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'seed_regions.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False
    )
    db: Session = session_factory()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _counts(db: Session) -> tuple[int, ...]:
    return (
        db.scalar(select(func.count()).select_from(Region)),
        db.scalar(select(func.count()).select_from(Country)),
        db.scalar(select(func.count()).select_from(Customer)),
        db.scalar(select(func.count()).select_from(RigOwner)),
        db.scalar(select(func.count()).select_from(Rig)),
        db.scalar(select(func.count()).select_from(Project)),
        db.scalar(select(func.count()).select_from(ServiceCompany)),
        db.scalar(select(func.count()).select_from(ServiceType)),
    )


def _assert_regional_records(db: Session) -> None:
    assert _counts(db) == (7, 25, 61, 30, 57, 7, 10, 11)

    countries = {
        country.code: country for country in db.scalars(select(Country)).all()
    }
    for code, region_code in LEGACY_COUNTRIES.items():
        country = countries[code]
        assert country.region.code == region_code
    for code, region_code in REGIONAL_COUNTRY_REGIONS.items():
        country = countries[code]
        assert country.region.code == region_code
        assert country.iso_alpha2 == code
        assert country.name

    # Customers / operators: exact profile values and review date.
    customers = {c.code: c for c in db.scalars(select(Customer)).all()}
    assert len(customers) == 61
    for profile in REGIONAL_CUSTOMERS:
        customer = customers[profile["code"]]
        assert customer.name == profile["name"]
        assert customer.country.code == profile["country"]
        assert customer.website == profile["website"]
        assert customer.source_url == profile["source_url"]
        assert customer.notes == profile["notes"]
        assert customer.verification_status == profile["status"]
        assert customer.is_active is True
        assert _as_utc(customer.last_verified_at) == REGIONAL_VERIFIED_AT
    regional_customers = [
        customers[profile["code"]] for profile in REGIONAL_CUSTOMERS
    ]
    counts = {status: 0 for status in REGIONAL_STATUS_COUNTS[Customer]}
    for customer in regional_customers:
        counts[customer.verification_status] += 1
    assert counts == REGIONAL_STATUS_COUNTS[Customer]

    # Rig owners / contractors.
    owners = {owner.code: owner for owner in db.scalars(select(RigOwner)).all()}
    assert len(owners) == 30
    for profile in REGIONAL_RIG_OWNERS:
        owner = owners[profile["code"]]
        assert owner.name == profile["name"]
        expected_country = profile["country"]
        assert (owner.country.code if owner.country else None) == expected_country
        assert owner.website == profile["website"]
        assert owner.source_url == profile["source_url"]
        assert owner.notes == profile["notes"]
        assert owner.verification_status == profile["status"]
        assert owner.is_active is True
        assert _as_utc(owner.last_verified_at) == REGIONAL_VERIFIED_AT
    regional_owners = [owners[p["code"]] for p in REGIONAL_RIG_OWNERS]
    counts = {status: 0 for status in REGIONAL_STATUS_COUNTS[RigOwner]}
    for owner in regional_owners:
        counts[owner.verification_status] += 1
    assert counts == REGIONAL_STATUS_COUNTS[RigOwner]

    # Rigs.
    rigs = {rig.code: rig for rig in db.scalars(select(Rig)).all()}
    assert len(rigs) == 57
    for profile in REGIONAL_RIGS:
        rig = rigs[profile["code"]]
        assert rig.name == profile["name"]
        assert rig.country.code == profile["country"]
        assert rig.rig_owner.code == profile["owner"]
        expected_customer = profile["customer"]
        assert (rig.customer.code if rig.customer else None) == expected_customer
        assert rig.rig_type == profile["rig_type"]
        assert rig.location == profile["location"]
        assert rig.water_depth_ft == profile["water_depth_ft"]
        assert rig.website == profile["website"]
        assert rig.source_url == profile["source_url"]
        assert rig.notes == profile["notes"]
        assert rig.verification_status == profile["status"]
        assert rig.is_active is True
        assert _as_utc(rig.last_verified_at) == REGIONAL_VERIFIED_AT

    regional_rigs = [rigs[p["code"]] for p in REGIONAL_RIGS]
    counts = {status: 0 for status in REGIONAL_STATUS_COUNTS[Rig]}
    per_owner = {code: 0 for code in RIGS_BY_OWNER}
    for rig in regional_rigs:
        counts[rig.verification_status] += 1
        per_owner[rig.rig_owner.code] += 1
    assert counts == REGIONAL_STATUS_COUNTS[Rig]
    assert per_owner == RIGS_BY_OWNER

    # Spot checks of customer linking and documented gaps.
    harvey = rigs["SD-HARVEY-WARD"]
    assert harvey.customer.code == "ARAMCO"
    assert harvey.water_depth_ft == 300
    assert harvey.verification_status == VerificationStatus.VERIFIED
    parameswara = rigs["SD-PARAMESWARA"]
    assert parameswara.customer is None
    assert parameswara.water_depth_ft is None
    assert "customer not listed" in parameswara.notes
    chaophraya = rigs["SD-CHAOPHRAYA"]
    assert chaophraya.customer is None
    assert "Chevron" in chaophraya.notes
    odyssey = rigs["SD-ODYSSEY"]
    assert odyssey.customer is None
    assert "QatarEnergy LNG" in odyssey.notes
    assert rigs["PVD-I"].verification_status == (
        VerificationStatus.PARTIALLY_VERIFIED
    )
    assert rigs["PVD-I"].water_depth_ft is None
    assert rigs["BORR-ARABIA-I"].water_depth_ft == 400
    assert rigs["BORR-ARABIA-III"].rig_type == "Jack-up (KFELS Super A Class)"
    assert rigs["ABAN-VIII"].water_depth_ft == 375
    assert rigs["JDC-HAKURYU-11"].water_depth_ft == 425
    assert rigs["APEX-MAERA"].water_depth_ft == 25
    assert rigs["APEX-RIG-2"].rig_type == "Land rig"

    # No projects or activities were invented for the new markets.
    regional_customer_ids = [c.id for c in regional_customers]
    regional_country_ids = [
        countries[code].id for code in REGIONAL_COUNTRY_REGIONS
    ]
    assert (
        db.scalar(
            select(func.count())
            .select_from(ActivityWindow)
            .where(ActivityWindow.country_id.in_(regional_country_ids))
        )
        == 0
    )
    assert (
        db.scalar(
            select(func.count())
            .select_from(Project)
            .where(Project.customer_id.in_(regional_customer_ids))
        )
        == 0
    )
    assert (
        db.scalar(
            select(func.count())
            .select_from(Project)
            .where(Project.rig_id.in_([r.id for r in regional_rigs]))
        )
        == 0
    )


def test_fresh_seed_reproduces_regional_records(isolated_db):
    assert seed_if_empty(isolated_db) is True
    _assert_regional_records(isolated_db)
    assert seed_master_data(isolated_db) is False
    assert seed_master_data(isolated_db) is False
    _assert_regional_records(isolated_db)


def test_regional_data_has_expected_profile_counts():
    assert len(REGIONAL_CUSTOMERS) == 42
    assert len(REGIONAL_RIG_OWNERS) == 23
    assert len(REGIONAL_RIGS) == 46
    # UAE and Indonesia already existed and carry both legacy and new records.
    assert {c["country"] for c in REGIONAL_CUSTOMERS} == (
        set(REGIONAL_COUNTRY_REGIONS) | {"AE", "ID"}
    )


def test_seed_master_data_upserts_countries_on_existing_database(isolated_db):
    assert seed_if_empty(isolated_db) is True

    # Simulate the pre-increment live database: 7 countries and their records.
    isolated_db.execute(
        delete(Rig).where(Rig.code.in_([r["code"] for r in REGIONAL_RIGS]))
    )
    isolated_db.execute(
        delete(RigOwner).where(
            RigOwner.code.in_([o["code"] for o in REGIONAL_RIG_OWNERS])
        )
    )
    isolated_db.execute(
        delete(Customer).where(
            Customer.code.in_([c["code"] for c in REGIONAL_CUSTOMERS])
        )
    )
    isolated_db.execute(
        delete(Country).where(Country.code.in_(list(REGIONAL_COUNTRY_REGIONS)))
    )
    isolated_db.commit()
    assert _counts(isolated_db) == (7, 7, 19, 7, 11, 7, 10, 11)

    legacy_todd = isolated_db.scalar(
        select(Customer).where(Customer.code == "TODD-NZ")
    )
    legacy_verified_at = _as_utc(legacy_todd.last_verified_at)

    assert seed_master_data(isolated_db) is True
    _assert_regional_records(isolated_db)
    assert seed_master_data(isolated_db) is False
    _assert_regional_records(isolated_db)

    isolated_db.expire_all()
    legacy_todd = isolated_db.scalar(
        select(Customer).where(Customer.code == "TODD-NZ")
    )
    assert _as_utc(legacy_todd.last_verified_at) == legacy_verified_at


def test_seed_preserves_manual_edits_without_duplicates(isolated_db):
    assert seed_if_empty(isolated_db) is True
    baseline_counts = _counts(isolated_db)

    aramco = isolated_db.scalar(
        select(Customer).where(Customer.code == "ARAMCO")
    )
    aramco.name = "Saudi Aramco (manual edit)"
    aramco.website = "https://manual.example/aramco"
    aramco.source_url = "https://manual.example/aramco/source"
    aramco.verification_status = VerificationStatus.VERIFIED
    aramco.last_verified_at = datetime(2026, 12, 19, tzinfo=timezone.utc)
    aramco.notes = "Manual operator note retained."

    dubai = isolated_db.scalar(
        select(Customer).where(Customer.code == "DUBAI-PETRO")
    )
    dubai.code = "DUBAI-PETRO-MANUAL"

    shelf = isolated_db.scalar(
        select(RigOwner).where(RigOwner.code == "SHELF")
    )
    shelf.name = "Shelf Drilling (manual owner edit)"
    shelf.website = "https://manual.example/shelf"
    shelf.notes = "Manual contractor note retained."

    pvd_one = isolated_db.scalar(select(Rig).where(Rig.code == "PVD-I"))
    pvd_one.name = "PV DRILLING I (manual rig edit)"
    pvd_one.notes = "Manual rig note retained."
    pvd_one.water_depth_ft = 123
    pvd_one.verification_status = VerificationStatus.VERIFIED

    isolated_db.commit()

    assert seed_master_data(isolated_db) is False
    assert seed_master_data(isolated_db) is False
    isolated_db.expire_all()
    assert _counts(isolated_db) == baseline_counts

    aramco = isolated_db.scalar(
        select(Customer).where(Customer.name == "Saudi Aramco (manual edit)")
    )
    assert aramco is not None
    assert aramco.code == "ARAMCO"
    assert aramco.website == "https://manual.example/aramco"
    assert aramco.source_url == "https://manual.example/aramco/source"
    assert aramco.notes == "Manual operator note retained."
    assert aramco.verification_status == VerificationStatus.VERIFIED
    assert _as_utc(aramco.last_verified_at) == datetime(
        2026, 12, 19, tzinfo=timezone.utc
    )

    dubai = isolated_db.scalar(
        select(Customer).where(Customer.code == "DUBAI-PETRO-MANUAL")
    )
    assert dubai is not None
    assert dubai.name == "Dubai Petroleum Establishment"
    assert isolated_db.scalar(
        select(Customer).where(Customer.code == "DUBAI-PETRO")
    ) is None

    shelf = isolated_db.scalar(
        select(RigOwner).where(RigOwner.code == "SHELF")
    )
    assert shelf is not None
    assert shelf.name == "Shelf Drilling (manual owner edit)"
    assert shelf.website == "https://manual.example/shelf"
    assert shelf.notes == "Manual contractor note retained."

    pvd_one = isolated_db.scalar(select(Rig).where(Rig.code == "PVD-I"))
    assert pvd_one is not None
    assert pvd_one.name == "PV DRILLING I (manual rig edit)"
    assert pvd_one.notes == "Manual rig note retained."
    assert pvd_one.water_depth_ft == 123
    assert pvd_one.verification_status == VerificationStatus.VERIFIED
    assert isolated_db.scalar(
        select(Rig).where(Rig.name == "PV DRILLING I")
    ) is None

    # Untouched regional records remain exact.
    odyssey = isolated_db.scalar(
        select(Rig).where(Rig.code == "SD-ODYSSEY")
    )
    assert odyssey.notes == next(
        p["notes"] for p in REGIONAL_RIGS if p["code"] == "SD-ODYSSEY"
    )
    assert odyssey.verification_status == VerificationStatus.VERIFIED
    assert _as_utc(odyssey.last_verified_at) == REGIONAL_VERIFIED_AT
