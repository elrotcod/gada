"""Master-data verification invariant (H-1) on PostgreSQL."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import VerificationStatus
from app.models import Customer, Rig, RigOwner, ServiceCompany, ServiceType
from app.schemas import CustomerUpdate
from app.services.errors import ValidationError as ServiceValidationError
from app.services.master import update_customer

VERIFICATION_MODELS = (Customer, Rig, RigOwner, ServiceCompany, ServiceType)


def test_seeded_verified_records_have_public_evidence(seeded_db: Session) -> None:
    for model in VERIFICATION_MODELS:
        rows = seeded_db.scalars(
            select(model).where(
                model.verification_status == VerificationStatus.VERIFIED
            )
        ).all()
        for row in rows:
            assert (row.source_url or "").strip() or (
                row.website or ""
            ).strip(), (
                f"{model.__tablename__} id={row.id} is VERIFIED without evidence"
            )


def test_verified_payload_without_evidence_is_rejected() -> None:
    with pytest.raises(PydanticValidationError):
        CustomerUpdate(verification_status=VerificationStatus.VERIFIED)


def test_service_guard_rejects_verified_record_without_evidence(
    seeded_db: Session,
) -> None:
    customer = seeded_db.scalar(select(Customer).order_by(Customer.id))
    assert customer is not None
    customer.verification_status = VerificationStatus.VERIFIED
    customer.website = None
    customer.source_url = None
    seeded_db.commit()

    with pytest.raises(ServiceValidationError, match="VERIFIED"):
        update_customer(
            seeded_db, customer.id, CustomerUpdate(notes="attempted edit")
        )


def test_verified_update_with_evidence_persists(seeded_db: Session) -> None:
    customer = seeded_db.scalar(
        select(Customer)
        .where(Customer.verification_status != VerificationStatus.VERIFIED)
        .order_by(Customer.id)
    )
    assert customer is not None
    customer_id = customer.id
    evidence = "https://example.test/evidence/customer"

    updated = update_customer(
        seeded_db,
        customer_id,
        CustomerUpdate(
            verification_status=VerificationStatus.VERIFIED,
            source_url=evidence,
            last_verified_at=datetime(2026, 12, 21, tzinfo=timezone.utc),
        ),
    )
    assert updated.verification_status == VerificationStatus.VERIFIED
    assert updated.source_url == evidence

    seeded_db.expire_all()
    reloaded = seeded_db.get(Customer, customer_id)
    assert reloaded is not None
    assert reloaded.verification_status == VerificationStatus.VERIFIED
    assert reloaded.source_url == evidence
    assert reloaded.last_verified_at is not None
    assert reloaded.last_verified_at.tzinfo is not None
