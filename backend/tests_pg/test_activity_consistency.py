"""Stage 4 Slice 1 consistency rules exercised on PostgreSQL."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums import ActivityStatus
from app.models import ActivityWindow, Customer, Project, Rig, ServiceCompany
from app.schemas import ActivityUpdate
from app.services.activities import create_activity, update_activity
from app.services.errors import ConflictError, ValidationError
from tests_pg.factories import activity_create_payload


def _unique(prefix: str) -> str:
    return f"STAGE4-{prefix}-{uuid.uuid4().hex[:8]}"


def _rig_by_code(db: Session, code: str) -> Rig:
    rig = db.scalar(select(Rig).where(Rig.code == code))
    assert rig is not None, f"Missing seeded rig {code}"
    return rig


def _payload_for_rig(db: Session, rig: Rig, **overrides):
    dims_company = db.scalar(
        select(ServiceCompany).where(ServiceCompany.is_active.is_(True))
    )
    assert dims_company is not None
    service_type = dims_company.service_types[0]
    values = {
        "region_id": rig.country.region_id,
        "country_id": rig.country_id,
        "customer_id": rig.customer_id,
        "rig_id": rig.id,
        "service_company_id": dims_company.id,
        "service_type_ids": [service_type.id],
    }
    values.update(overrides)
    return activity_create_payload(db, **values)


def test_same_rig_overlapping_create_and_edit_rejected(seeded_db: Session):
    rig = _rig_by_code(seeded_db, "NTP-1")
    anchor = create_activity(
        seeded_db,
        _payload_for_rig(
            seeded_db,
            rig,
            title="Stage4 PG overlap anchor",
            start_date=date(2030, 1, 10),
            end_date=date(2030, 1, 20),
        ),
    )
    with pytest.raises(ConflictError) as create_exc:
        create_activity(
            seeded_db,
            _payload_for_rig(
                seeded_db,
                rig,
                title="Stage4 PG overlapping create",
                start_date=date(2030, 1, 20),
                end_date=date(2030, 1, 25),
            ),
        )
    assert create_exc.value.status_code == 409
    assert create_exc.value.extra["code"] == "RIG_OVERLAP"
    assert create_exc.value.extra["rig_id"] == rig.id
    conflict = create_exc.value.extra["conflicts"][0]
    assert conflict["activity_id"] == anchor.id
    assert conflict["gad_activity_id"] == anchor.gad_activity_id
    assert conflict["title"] == anchor.title
    assert conflict["start_date"] == "2030-01-10"
    assert conflict["end_date"] == "2030-01-20"

    second = create_activity(
        seeded_db,
        _payload_for_rig(
            seeded_db,
            rig,
            title="Stage4 PG overlap second",
            start_date=date(2030, 2, 1),
            end_date=date(2030, 2, 5),
        ),
    )
    third = create_activity(
        seeded_db,
        _payload_for_rig(
            seeded_db,
            rig,
            title="Stage4 PG overlap third",
            start_date=date(2030, 2, 10),
            end_date=date(2030, 2, 15),
        ),
    )
    with pytest.raises(ConflictError) as edit_exc:
        update_activity(
            seeded_db,
            second.id,
            ActivityUpdate(end_date=date(2030, 2, 10)),
        )
    assert edit_exc.value.extra["conflicts"][0]["activity_id"] == third.id

    # A schedule-preserving edit remains valid, and self-overlap is excluded.
    allowed = update_activity(
        seeded_db,
        second.id,
        ActivityUpdate(end_date=date(2030, 2, 6), notes="still clear"),
    )
    assert allowed.end_date == date(2030, 2, 6)


def test_non_overlapping_same_rig_and_different_rig_overlap_accepted(
    seeded_db: Session,
):
    ntp1 = _rig_by_code(seeded_db, "NTP-1")
    first = create_activity(
        seeded_db,
        _payload_for_rig(
            seeded_db,
            ntp1,
            start_date=date(2030, 3, 1),
            end_date=date(2030, 3, 5),
        ),
    )
    adjacent = create_activity(
        seeded_db,
        _payload_for_rig(
            seeded_db,
            ntp1,
            start_date=date(2030, 3, 6),
            end_date=date(2030, 3, 10),
        ),
    )
    assert first.id != adjacent.id

    ap2 = _rig_by_code(seeded_db, "AP-2")
    different_rig = create_activity(
        seeded_db,
        _payload_for_rig(
            seeded_db,
            ap2,
            start_date=date(2030, 3, 1),
            end_date=date(2030, 3, 5),
        ),
    )
    assert different_rig.rig_id == ap2.id


def test_customer_cannot_be_cleared_while_rig_remains(seeded_db: Session):
    rig = _rig_by_code(seeded_db, "NTP-1")
    assert rig.customer_id is not None
    activity = create_activity(
        seeded_db,
        _payload_for_rig(
            seeded_db,
            rig,
            start_date=date(2030, 4, 1),
            end_date=date(2030, 4, 5),
        ),
    )
    with pytest.raises(ValidationError) as exc:
        update_activity(
            seeded_db,
            activity.id,
            ActivityUpdate(customer_id=None),
        )
    assert "Customer cannot be cleared" in exc.value.detail

    skyros = _rig_by_code(seeded_db, "TO-SKYROS")
    assert skyros.customer_id is None
    cleared = update_activity(
        seeded_db,
        activity.id,
        ActivityUpdate(rig_id=skyros.id, customer_id=None),
    )
    assert cleared.rig_id == skyros.id
    assert cleared.customer_id is None


def test_inactive_master_records_cannot_be_newly_linked(seeded_db: Session):
    ms1 = _rig_by_code(seeded_db, "MS-1")
    assert ms1.is_active is False
    with pytest.raises(ValidationError) as rig_exc:
        create_activity(
            seeded_db,
            _payload_for_rig(
                seeded_db,
                ms1,
                start_date=date(2030, 5, 1),
                end_date=date(2030, 5, 2),
            ),
        )
    assert "inactive" in rig_exc.value.detail.lower()

    # Ensure at least one test-local record exists for each master type so the
    # assertions do not depend on which seeded rows happen to be inactive.
    ntp1 = _rig_by_code(seeded_db, "NTP-1")
    country_id = ntp1.country_id
    active_customer = Customer(
        code=_unique("CUST"),
        name=_unique("Customer"),
        country_id=country_id,
        is_active=True,
    )
    seeded_db.add(active_customer)
    seeded_db.flush()

    inactive_customer_rig = Rig(
        code=_unique("RIGC"),
        name=_unique("Rig for inactive customer"),
        country_id=country_id,
        customer_id=active_customer.id,
        is_active=True,
    )
    seeded_db.add(inactive_customer_rig)
    seeded_db.flush()
    active_customer.is_active = False
    seeded_db.flush()
    with pytest.raises(ValidationError) as customer_exc:
        create_activity(
            seeded_db,
            _payload_for_rig(
                seeded_db,
                inactive_customer_rig,
                customer_id=inactive_customer_rig.customer_id
                if inactive_customer_rig.customer_id is not None
                else active_customer.id,
                region_id=inactive_customer_rig.country.region_id,
                country_id=inactive_customer_rig.country_id,
                rig_id=inactive_customer_rig.id,
                start_date=date(2030, 5, 1),
                end_date=date(2030, 5, 2),
            ),
        )
    # Rig and customer share the same country; the inactive customer guard fires
    # before creation can proceed.
    assert "inactive" in customer_exc.value.detail.lower()

    inactive_rig = Rig(
        code=_unique("RIGI"),
        name=_unique("Inactive rig"),
        country_id=country_id,
        customer_id=None,
        is_active=False,
    )
    seeded_db.add(inactive_rig)
    seeded_db.flush()
    with pytest.raises(ValidationError) as inactive_rig_exc:
        create_activity(
            seeded_db,
            _payload_for_rig(
                seeded_db,
                inactive_rig,
                start_date=date(2030, 5, 1),
                end_date=date(2030, 5, 2),
            ),
        )
    assert "inactive" in inactive_rig_exc.value.detail.lower()

    company = seeded_db.scalar(
        select(ServiceCompany).where(ServiceCompany.is_active.is_(True))
    )
    assert company is not None
    inactive_project = Project(
        code=_unique("PROJ"),
        name=_unique("Inactive project"),
        rig_id=ntp1.id,
        customer_id=ntp1.customer_id,
        is_active=False,
    )
    seeded_db.add(inactive_project)
    seeded_db.flush()
    with pytest.raises(ValidationError) as project_exc:
        create_activity(
            seeded_db,
            _payload_for_rig(
                seeded_db,
                ntp1,
                project_id=inactive_project.id,
                start_date=date(2030, 5, 1),
                end_date=date(2030, 5, 2),
            ),
        )
    assert "inactive" in project_exc.value.detail.lower()

    inactive_company = ServiceCompany(
        code=_unique("COMP"),
        name=_unique("Inactive company"),
        color="#123456",
        accent_color="#ABCDEF",
        text_color="#FFFFFF",
        sort_order=999,
        is_active=False,
        service_types=[company.service_types[0]],
    )
    seeded_db.add(inactive_company)
    seeded_db.flush()
    with pytest.raises(ValidationError) as company_exc:
        create_activity(
            seeded_db,
            _payload_for_rig(
                seeded_db,
                ntp1,
                service_company_id=inactive_company.id,
                service_company_ids=[inactive_company.id],
                service_type_ids=[inactive_company.service_types[0].id],
                start_date=date(2030, 5, 1),
                end_date=date(2030, 5, 2),
            ),
        )
    assert "inactive" in company_exc.value.detail.lower()


def test_seeded_inactive_rig_history_remains_editable(seeded_db: Session):
    ms1 = _rig_by_code(seeded_db, "MS-1")
    assert ms1.is_active is False
    activity = seeded_db.scalar(
        select(ActivityWindow)
        .where(ActivityWindow.rig_id == ms1.id)
        .order_by(ActivityWindow.id)
    )
    assert activity is not None
    before = (
        activity.rig_id,
        activity.customer_id,
        activity.project_id,
    )
    updated = update_activity(
        seeded_db,
        activity.id,
        ActivityUpdate(notes="Stage4 historical inactive rig edit"),
    )
    assert updated.rig_id == before[0]
    assert updated.customer_id == before[1]
    assert updated.project_id == before[2]
    assert updated.rig.is_active is False


def test_all_inactive_historical_links_remain_editable(seeded_db: Session):
    country = _rig_by_code(seeded_db, "NTP-1").country
    ml = seeded_db.scalar(
        select(ServiceCompany)
        .where(ServiceCompany.is_active.is_(True))
        .order_by(ServiceCompany.id)
    )
    assert ml is not None and ml.service_types
    customer = Customer(
        code=_unique("HISTC"),
        name=_unique("Historical customer"),
        country_id=country.id,
        is_active=True,
    )
    seeded_db.add(customer)
    seeded_db.flush()
    rig = Rig(
        code=_unique("HISTR"),
        name=_unique("Historical rig"),
        country_id=country.id,
        customer_id=customer.id,
        is_active=True,
    )
    seeded_db.add(rig)
    seeded_db.flush()
    project = Project(
        code=_unique("HISTP"),
        name=_unique("Historical project"),
        rig_id=rig.id,
        customer_id=customer.id,
        is_active=True,
    )
    seeded_db.add(project)
    seeded_db.flush()
    company = ServiceCompany(
        code=_unique("HISTCO"),
        name=_unique("Historical company"),
        color="#123456",
        accent_color="#ABCDEF",
        text_color="#FFFFFF",
        sort_order=998,
        is_active=True,
        service_types=[ml.service_types[0]],
    )
    seeded_db.add(company)
    seeded_db.flush()

    created = create_activity(
        seeded_db,
        _payload_for_rig(
            seeded_db,
            rig,
            project_id=project.id,
            service_company_id=company.id,
            service_company_ids=[company.id],
            service_type_ids=[company.service_types[0].id],
            start_date=date(2030, 6, 1),
            end_date=date(2030, 6, 5),
        ),
    )
    for record in (customer, rig, project, company):
        record.is_active = False
    seeded_db.flush()

    updated = update_activity(
        seeded_db,
        created.id,
        ActivityUpdate(
            title="Stage4 historical links preserved",
            notes="Retained inactive links",
            start_date=date(2030, 6, 2),
            end_date=date(2030, 6, 6),
            status=ActivityStatus.CONFIRMED,
        ),
    )
    assert updated.customer_id == customer.id
    assert updated.rig_id == rig.id
    assert updated.project_id == project.id
    assert updated.service_company_id == company.id
    assert updated.customer.is_active is False
    assert updated.rig.is_active is False
    assert updated.project.is_active is False
    assert updated.service_company.is_active is False
