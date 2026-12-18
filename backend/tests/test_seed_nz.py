"""Focused tests for the approved New Zealand master-data seed."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.enums import VerificationStatus
from app.models import (
    ActivityWindow,
    Base,
    Country,
    Customer,
    Project,
    Rig,
    RigOwner,
    ServiceCompany,
    ServiceType,
)
from app.services.seed import VERIFIED_AT, seed_if_empty, seed_master_data

NZPM_SOURCE_URL = (
    "https://gis.nzpam.govt.nz/server/rest/services/Public/"
    "Permits_Petroleum_Layers/FeatureServer/1"
)

APPROVED_NZ_CUSTOMERS = {
    "TODD-NZ": {
        "name": "Todd Energy",
        "website": "https://toddenergy.co.nz/",
        "source_url": "https://toddenergy.co.nz/our-business/",
        "notes": (
            "Verified operator and 100% New Zealand owned/operated. Official "
            "Todd business page reviewed 16 Dec 2026."
        ),
    },
    "OMV-NZ": {
        "name": "OMV New Zealand",
        "website": "https://www.omv.co.nz/",
        "source_url": "https://www.omv.com/en/omv-in-new-zealand",
        "notes": (
            "Verified New Zealand operator. Official OMV New Zealand page "
            "confirms active operations and operated interests in Maari, "
            "Pohokura and Maui. Reviewed 16 Dec 2026."
        ),
    },
    "BEACH-NZ": {
        "name": "Beach Energy Resources NZ (Kupe) Limited",
        "website": "https://beachenergy.com.au/",
        "source_url": "https://beachenergy.com.au/new-zealand/",
        "notes": (
            "Verified operator of the Kupe field and gas processing plant. "
            "Distinct legal operator record from Beach Energy Australia; no "
            "group relationship asserted. Reviewed 16 Dec 2026."
        ),
    },
    "WESTSIDE-NZ": {
        "name": "Westside New Zealand",
        "website": None,
        "source_url": NZPM_SOURCE_URL,
        "notes": (
            "Verified operator in the official NZP&M active petroleum permit "
            "layer for PMP 38155 Kauri and PMP 38151 Rimu. Corporate website "
            "not independently verified. Reviewed 16 Dec 2026."
        ),
    },
    "CHEAL-NZ": {
        "name": "Cheal Petroleum",
        "website": None,
        "source_url": NZPM_SOURCE_URL,
        "notes": (
            "Verified operator in the official NZP&M active petroleum permit "
            "layer for PMP 38156 Cheal and Cardiff and PMP 60291 Cheal East. "
            "Corporate website not independently verified. Reviewed 16 Dec "
            "2026."
        ),
    },
    "MATAHIO-NZ": {
        "name": "Matahio NZ Onshore",
        "website": None,
        "source_url": NZPM_SOURCE_URL,
        "notes": (
            "Verified operator in the official NZP&M active petroleum permit "
            "layer for PMP 61528 Puka, PMP 53803 Sidewinder and PMP 60454 "
            "Supplejack. Reviewed 16 Dec 2026."
        ),
    },
    "TARANAKI-VENTURES-NZ": {
        "name": "Taranaki Ventures",
        "website": None,
        "source_url": NZPM_SOURCE_URL,
        "notes": (
            "Verified operator in the official NZP&M active petroleum permit "
            "layer for PEP 51150 Eltham and PMP 55491 Copper Moki. Reviewed "
            "16 Dec 2026."
        ),
    },
}

APPROVED_NZ_RIG_OWNER = {
    "TODD-NZ": {
        "name": "Todd Energy",
        "website": "https://toddenergy.co.nz/",
        "source_url": "https://toddenergy.co.nz/our-business/",
        "notes": (
            "Verified rig owner. Official Todd business page records "
            "acquisition of its own Big Ben drilling rig. The rig itself is "
            "not added in Increment A. Reviewed 16 Dec 2026."
        ),
    }
}

UNAPPROVED_NZ_TOKENS = (
    "greymouth",
    "nzec",
    "kaheru",
    "jetex",
    "big ben",
    "mb century",
)


@pytest.fixture()
def isolated_db(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'seed_nz.db'}",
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


def _assert_verified_date(value: datetime | None) -> None:
    assert value is not None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    assert value == VERIFIED_AT
    assert value.date() == date(2026, 12, 16)


def _assert_approved_nz_records(db: Session) -> None:
    nz = db.scalar(select(Country).where(Country.code == "NZ"))
    au = db.scalar(select(Country).where(Country.code == "AU"))
    assert nz is not None
    assert au is not None
    assert nz.region.code == "OC"

    customers = db.scalars(
        select(Customer).where(Customer.country_id == nz.id)
    ).all()
    customers_by_code = {customer.code: customer for customer in customers}
    assert set(customers_by_code) == set(APPROVED_NZ_CUSTOMERS)
    for code, expected in APPROVED_NZ_CUSTOMERS.items():
        customer = customers_by_code[code]
        assert customer.name == expected["name"]
        assert customer.website == expected["website"]
        assert customer.source_url == expected["source_url"]
        assert customer.notes == expected["notes"]
        assert customer.verification_status == VerificationStatus.VERIFIED
        assert customer.is_active is True
        _assert_verified_date(customer.last_verified_at)

    owners = db.scalars(
        select(RigOwner).where(RigOwner.country_id == nz.id)
    ).all()
    owners_by_code = {owner.code: owner for owner in owners}
    assert set(owners_by_code) == set(APPROVED_NZ_RIG_OWNER)
    for code, expected in APPROVED_NZ_RIG_OWNER.items():
        owner = owners_by_code[code]
        assert owner.name == expected["name"]
        assert owner.website == expected["website"]
        assert owner.source_url == expected["source_url"]
        assert owner.notes == expected["notes"]
        assert owner.verification_status == VerificationStatus.VERIFIED
        assert owner.is_active is True
        _assert_verified_date(owner.last_verified_at)

    # Beach Energy Australia stays a separate Australian record.
    beach_au = db.scalar(select(Customer).where(Customer.code == "BPT"))
    assert beach_au is not None
    assert beach_au.name == "Beach Energy"
    assert beach_au.country_id == au.id
    assert beach_au.id != customers_by_code["BEACH-NZ"].id

    # No unapproved NZ candidates, rigs, projects or activities are seeded.
    records = [
        *db.scalars(select(Customer)).all(),
        *db.scalars(select(RigOwner)).all(),
    ]
    for record in records:
        label = f"{record.name} {record.code}".lower()
        assert not any(token in label for token in UNAPPROVED_NZ_TOKENS)

    nz_customer_ids = [customer.id for customer in customers]
    assert db.scalar(select(func.count()).select_from(Rig)) == 57
    assert db.scalar(select(func.count()).select_from(Project)) == 7
    assert db.scalar(select(func.count()).select_from(ServiceCompany)) == 10
    assert db.scalar(select(func.count()).select_from(ServiceType)) == 11
    assert (
        db.scalar(
            select(func.count())
            .select_from(Rig)
            .where(Rig.country_id == nz.id)
        )
        == 0
    )
    assert (
        db.scalar(
            select(func.count())
            .select_from(Rig)
            .where(Rig.customer_id.in_(nz_customer_ids))
        )
        == 0
    )
    assert (
        db.scalar(
            select(func.count())
            .select_from(Rig)
            .where(Rig.rig_owner_id.in_([owner.id for owner in owners]))
        )
        == 0
    )
    assert (
        db.scalar(
            select(func.count())
            .select_from(Project)
            .where(Project.customer_id.in_(nz_customer_ids))
        )
        == 0
    )
    assert (
        db.scalar(
            select(func.count())
            .select_from(ActivityWindow)
            .where(ActivityWindow.country_id == nz.id)
        )
        == 0
    )
    assert db.scalar(select(func.count()).select_from(Customer)) == 61
    assert db.scalar(select(func.count()).select_from(RigOwner)) == 30


def test_fresh_seed_reproduces_approved_new_zealand_records(isolated_db):
    assert seed_if_empty(isolated_db) is True

    _assert_approved_nz_records(isolated_db)
    assert seed_master_data(isolated_db) is False
    assert seed_master_data(isolated_db) is False
    _assert_approved_nz_records(isolated_db)


def test_seed_preserves_manual_edits_without_duplicates(isolated_db):
    assert seed_if_empty(isolated_db) is True

    def counts():
        return (
            isolated_db.scalar(select(func.count()).select_from(Customer)),
            isolated_db.scalar(select(func.count()).select_from(RigOwner)),
            isolated_db.scalar(select(func.count()).select_from(Rig)),
            isolated_db.scalar(select(func.count()).select_from(Project)),
            isolated_db.scalar(select(func.count()).select_from(ServiceCompany)),
            isolated_db.scalar(select(func.count()).select_from(ServiceType)),
            isolated_db.scalar(select(func.count()).select_from(ActivityWindow)),
        )

    baseline_counts = counts()
    baseline_customer_ids = set(isolated_db.scalars(select(Customer.id)).all())
    baseline_owner_ids = set(isolated_db.scalars(select(RigOwner.id)).all())

    todd = isolated_db.scalar(
        select(Customer).where(Customer.code == "TODD-NZ")
    )
    assert todd is not None
    todd.name = "Todd Energy (manual edit)"
    todd.website = "https://manual.example/todd"
    todd.source_url = "https://manual.example/todd/source"
    todd.verification_status = VerificationStatus.PARTIALLY_VERIFIED
    todd.last_verified_at = datetime(2026, 12, 17, tzinfo=timezone.utc)
    todd.notes = "Manual customer note retained."

    westside = isolated_db.scalar(
        select(Customer).where(Customer.code == "WESTSIDE-NZ")
    )
    assert westside is not None
    westside.website = "https://manual.example/westside"
    westside.notes = "Manual Westside note retained."

    beach_nz = isolated_db.scalar(
        select(Customer).where(Customer.code == "BEACH-NZ")
    )
    assert beach_nz is not None
    beach_nz.code = "BEACH-NZ-MANUAL"

    owner = isolated_db.scalar(
        select(RigOwner).where(RigOwner.code == "TODD-NZ")
    )
    assert owner is not None
    owner.name = "Todd Energy (manual owner edit)"
    owner.website = "https://manual.example/owner"
    owner.notes = "Manual rig-owner note retained."

    isolated_db.commit()

    assert seed_master_data(isolated_db) is False
    assert seed_master_data(isolated_db) is False

    isolated_db.expire_all()
    assert counts() == baseline_counts
    assert set(isolated_db.scalars(select(Customer.id)).all()) == baseline_customer_ids
    assert set(isolated_db.scalars(select(RigOwner.id)).all()) == baseline_owner_ids

    todd = isolated_db.scalar(
        select(Customer).where(Customer.name == "Todd Energy (manual edit)")
    )
    assert todd is not None
    assert todd.website == "https://manual.example/todd"
    assert todd.source_url == "https://manual.example/todd/source"
    assert todd.notes == "Manual customer note retained."
    assert todd.verification_status == VerificationStatus.PARTIALLY_VERIFIED
    assert todd.last_verified_at is not None
    assert todd.last_verified_at.replace(tzinfo=timezone.utc) == datetime(
        2026, 12, 17, tzinfo=timezone.utc
    )

    westside = isolated_db.scalar(
        select(Customer).where(Customer.code == "WESTSIDE-NZ")
    )
    assert westside is not None
    assert westside.website == "https://manual.example/westside"
    assert westside.notes == "Manual Westside note retained."

    beach_nz = isolated_db.scalar(
        select(Customer).where(Customer.code == "BEACH-NZ-MANUAL")
    )
    assert beach_nz is not None
    assert beach_nz.name == "Beach Energy Resources NZ (Kupe) Limited"

    owner = isolated_db.scalar(
        select(RigOwner).where(RigOwner.code == "TODD-NZ")
    )
    assert owner is not None
    assert owner.name == "Todd Energy (manual owner edit)"
    assert owner.website == "https://manual.example/owner"
    assert owner.notes == "Manual rig-owner note retained."

    # Untouched approved records remain exact.
    cheal = isolated_db.scalar(
        select(Customer).where(Customer.code == "CHEAL-NZ")
    )
    assert cheal is not None
    assert cheal.notes == APPROVED_NZ_CUSTOMERS["CHEAL-NZ"]["notes"]
    assert cheal.verification_status == VerificationStatus.VERIFIED
    _assert_verified_date(cheal.last_verified_at)
