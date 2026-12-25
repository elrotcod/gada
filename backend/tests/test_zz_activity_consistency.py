"""Stage 4 Slice 1: activity consistency, overlap and inactive-link rules."""

from __future__ import annotations

import uuid

import pytest

from app.database import SessionLocal
from app.models import (
    ActivityWindow,
    Customer,
    Project,
    Rig,
    ServiceCompany,
)


def _unique(label: str) -> str:
    return f"Stage4-{label}-{uuid.uuid4().hex[:8]}"


class MasterFactory:
    """Creates isolated master records and removes them after the test."""

    def __init__(self, client) -> None:
        self.client = client
        self.bootstrap = client.get("/api/v1/bootstrap").json()
        self.australia = next(
            country
            for country in self.bootstrap["countries"]
            if country["code"] == "AU"
        )
        self._activity_ids: list[int] = []
        self._company_ids: list[int] = []
        self._project_ids: list[int] = []
        self._rig_ids: list[int] = []
        self._customer_ids: list[int] = []

    def track_activity(self, activity_id: int) -> None:
        self._activity_ids.append(activity_id)

    def customer(self, **overrides) -> dict:
        payload = {
            "name": _unique("Customer"),
            "country_id": self.australia["id"],
            "verification_status": "UNVERIFIED",
        }
        payload.update(overrides)
        response = self.client.post("/api/v1/customers", json=payload)
        assert response.status_code == 201, response.text
        body = response.json()
        self._customer_ids.append(body["id"])
        return body

    def rig(self, *, customer_id: int | None = None, **overrides) -> dict:
        payload = {
            "name": _unique("Rig"),
            "country_id": self.australia["id"],
            "customer_id": customer_id,
            "verification_status": "UNVERIFIED",
        }
        payload.update(overrides)
        response = self.client.post("/api/v1/rigs", json=payload)
        assert response.status_code == 201, response.text
        body = response.json()
        self._rig_ids.append(body["id"])
        return body

    def project(self, *, rig_id: int, customer_id: int, **overrides) -> dict:
        payload = {
            "name": _unique("Project"),
            "rig_id": rig_id,
            "customer_id": customer_id,
        }
        payload.update(overrides)
        response = self.client.post("/api/v1/projects", json=payload)
        assert response.status_code == 201, response.text
        body = response.json()
        self._project_ids.append(body["id"])
        return body

    def company(self, *, service_type_ids: list[int], **overrides) -> dict:
        payload = {
            "name": _unique("Company"),
            "color": "#123456",
            "accent_color": "#ABCDEF",
            "service_type_ids": service_type_ids,
        }
        payload.update(overrides)
        response = self.client.post("/api/v1/companies", json=payload)
        assert response.status_code == 201, response.text
        body = response.json()
        self._company_ids.append(body["id"])
        return body

    def activity_payload(
        self,
        *,
        rig: dict | None = None,
        customer_id: int | None = "__rig__",
        project_id: int | None = None,
        company_id: int | None = None,
        service_type_ids: list[int] | None = None,
        start_date: str = "2030-01-01",
        end_date: str = "2030-01-05",
        title: str | None = None,
    ) -> dict:
        if rig is None:
            default_rig = next(
                item
                for item in self.bootstrap["rigs"]
                if item["code"] == "TO-SKYROS"
            )
            rig = {
                "id": default_rig["id"],
                "country_id": default_rig["country_id"],
                "customer_id": default_rig["customer_id"],
            }
        country = next(
            item
            for item in self.bootstrap["countries"]
            if item["id"] == rig["country_id"]
        )
        if customer_id == "__rig__":
            customer_id = rig["customer_id"]
        if company_id is None:
            company = next(
                item
                for item in self.bootstrap["companies"]
                if item["code"] == "OFI"
            )
            company_id = company["id"]
        if service_type_ids is None:
            service_type_ids = [
                next(
                    item["id"]
                    for item in self.bootstrap["service_types"]
                    if item["code"] == "ML"
                )
            ]
        return {
            "title": title or _unique("Activity"),
            "region_id": country["region_id"],
            "country_id": country["id"],
            "customer_id": customer_id,
            "rig_id": rig["id"],
            "project_id": project_id,
            "service_company_id": company_id,
            "service_company_ids": [company_id],
            "service_type_ids": service_type_ids,
            "start_date": start_date,
            "end_date": end_date,
            "status": "PLANNED",
        }

    def cleanup(self) -> None:
        for activity_id in self._activity_ids:
            response = self.client.delete(f"/api/v1/activities/{activity_id}")
            assert response.status_code in (204, 404), response.text
        db = SessionLocal()
        try:
            for model, ids in (
                (ActivityWindow, []),
                (Project, self._project_ids),
                (Rig, self._rig_ids),
                (Customer, self._customer_ids),
                (ServiceCompany, self._company_ids),
            ):
                for item_id in ids:
                    obj = db.get(model, item_id)
                    if obj is not None:
                        db.delete(obj)
            db.commit()
        finally:
            db.close()


@pytest.fixture()
def masters(client):
    factory = MasterFactory(client)
    try:
        yield factory
    finally:
        factory.cleanup()


def _create(client, masters: MasterFactory, **overrides) -> dict:
    payload = masters.activity_payload(**overrides)
    response = client.post("/api/v1/activities", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    masters.track_activity(body["id"])
    return body


def test_same_rig_overlap_create_rejected_with_structured_details(
    client, masters
):
    first = _create(
        client,
        masters,
        start_date="2030-01-10",
        end_date="2030-01-20",
        title="Stage4 overlap anchor",
    )

    overlapping = client.post(
        "/api/v1/activities",
        json=masters.activity_payload(
            start_date="2030-01-20",
            end_date="2030-01-25",
            title="Stage4 overlapping create",
        ),
    )
    assert overlapping.status_code == 409, overlapping.text
    body = overlapping.json()
    assert body["code"] == "RIG_OVERLAP"
    assert body["rig_id"] == first["rig_id"]
    assert body["rig_name"] == first["rig"]["name"]
    assert body["conflicts"] == [
        {
            "activity_id": first["id"],
            "gad_activity_id": first["gad_activity_id"],
            "title": first["title"],
            "start_date": "2030-01-10",
            "end_date": "2030-01-20",
        }
    ]
    assert first["gad_activity_id"] in body["detail"]
    assert first["title"] in body["detail"]
    assert "2030-01-10" in body["detail"]
    assert "2030-01-20" in body["detail"]


def test_same_rig_overlap_edit_rejected_and_self_update_allowed(
    client, masters
):
    first = _create(
        client,
        masters,
        start_date="2030-02-01",
        end_date="2030-02-05",
    )
    second = _create(
        client,
        masters,
        start_date="2030-02-10",
        end_date="2030-02-15",
    )

    blocked = client.patch(
        f"/api/v1/activities/{first['id']}",
        json={"end_date": "2030-02-10"},
    )
    assert blocked.status_code == 409, blocked.text
    body = blocked.json()
    assert body["code"] == "RIG_OVERLAP"
    assert body["conflicts"][0]["activity_id"] == second["id"]
    assert body["conflicts"][0]["gad_activity_id"] == second["gad_activity_id"]

    # Extending into empty space on the same rig does not conflict with self.
    allowed = client.patch(
        f"/api/v1/activities/{first['id']}",
        json={"end_date": "2030-02-06"},
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["end_date"] == "2030-02-06"


def test_placeholder_rig_overlap_allowed_but_real_rig_overlap_still_rejected(
    client, masters
):
    placeholder_rig = masters.rig(
        code="UNASSIGNED",
        name="Unassigned — rig not recorded",
        customer_id=None,
    )
    first = _create(
        client,
        masters,
        rig=placeholder_rig,
        customer_id=None,
        start_date="2031-01-01",
        end_date="2031-01-31",
        title="Placeholder rig first unknown",
    )
    overlapping_placeholder = _create(
        client,
        masters,
        rig=placeholder_rig,
        customer_id=None,
        start_date="2031-01-15",
        end_date="2031-02-15",
        title="Placeholder rig second unknown",
    )
    assert first["rig_id"] == placeholder_rig["id"]
    assert overlapping_placeholder["rig_id"] == placeholder_rig["id"]
    assert overlapping_placeholder["status"] == "PLANNED"

    customer = masters.customer()
    real_rig = masters.rig(
        code=f"REAL-{uuid.uuid4().hex[:8]}",
        customer_id=customer["id"],
    )
    real_first = _create(
        client,
        masters,
        rig=real_rig,
        customer_id=customer["id"],
        start_date="2031-01-01",
        end_date="2031-01-31",
        title="Real rig anchor",
    )
    blocked = client.post(
        "/api/v1/activities",
        json=masters.activity_payload(
            rig=real_rig,
            customer_id=customer["id"],
            start_date="2031-01-15",
            end_date="2031-02-15",
            title="Real rig overlapping create",
        ),
    )
    assert blocked.status_code == 409, blocked.text
    body = blocked.json()
    assert body["code"] == "RIG_OVERLAP"
    assert body["rig_id"] == real_rig["id"]
    assert body["conflicts"][0]["activity_id"] == real_first["id"]


def test_non_overlapping_same_rig_and_different_rig_overlap_accepted(
    client, masters
):
    _create(
        client,
        masters,
        start_date="2030-03-01",
        end_date="2030-03-05",
    )
    adjacent = _create(
        client,
        masters,
        start_date="2030-03-06",
        end_date="2030-03-10",
    )
    assert adjacent["start_date"] == "2030-03-06"

    other_customer = masters.customer()
    other_rig = masters.rig(customer_id=other_customer["id"])
    different = _create(
        client,
        masters,
        rig=other_rig,
        customer_id=other_customer["id"],
        start_date="2030-03-01",
        end_date="2030-03-05",
    )
    assert different["rig_id"] == other_rig["id"]


def test_customer_and_rig_relationship_rules(client, masters):
    customer_a = masters.customer()
    customer_b = masters.customer()
    rig_a = masters.rig(customer_id=customer_a["id"])

    mismatch = client.post(
        "/api/v1/activities",
        json=masters.activity_payload(
            rig=rig_a,
            customer_id=customer_b["id"],
            start_date="2030-04-01",
            end_date="2030-04-05",
        ),
    )
    assert mismatch.status_code == 422
    assert "does not match" in mismatch.json()["detail"]

    created = _create(
        client,
        masters,
        rig=rig_a,
        customer_id=customer_a["id"],
        start_date="2030-04-01",
        end_date="2030-04-05",
    )
    cleared = client.patch(
        f"/api/v1/activities/{created['id']}",
        json={"customer_id": None},
    )
    assert cleared.status_code == 422, cleared.text
    assert "Customer cannot be cleared" in cleared.json()["detail"]
    assert "Clear Rig" in cleared.json()["detail"]

    unassigned_rig = masters.rig(customer_id=None)
    switched = client.patch(
        f"/api/v1/activities/{created['id']}",
        json={"rig_id": unassigned_rig["id"], "customer_id": None},
    )
    assert switched.status_code == 200, switched.text
    assert switched.json()["rig_id"] == unassigned_rig["id"]
    assert switched.json()["customer_id"] is None


def test_inactive_master_records_cannot_be_newly_linked(client, masters):
    bootstrap = masters.bootstrap
    ml = next(
        item["id"]
        for item in bootstrap["service_types"]
        if item["code"] == "ML"
    )

    inactive_customer = masters.customer()
    inactive_customer_rig = masters.rig(customer_id=inactive_customer["id"])
    active_customer = masters.customer()
    active_rig = masters.rig(customer_id=active_customer["id"])
    client.patch(
        f"/api/v1/customers/{inactive_customer['id']}",
        json={"is_active": False},
    )
    rejected_customer = client.post(
        "/api/v1/activities",
        json=masters.activity_payload(
            rig=inactive_customer_rig,
            customer_id=inactive_customer["id"],
            start_date="2030-05-01",
            end_date="2030-05-02",
        ),
    )
    assert rejected_customer.status_code == 422
    assert "inactive" in rejected_customer.json()["detail"].lower()

    inactive_rig = masters.rig(customer_id=None)
    client.patch(
        f"/api/v1/rigs/{inactive_rig['id']}",
        json={"is_active": False},
    )
    rejected_rig = client.post(
        "/api/v1/activities",
        json=masters.activity_payload(
            rig=inactive_rig,
            customer_id=None,
            start_date="2030-05-01",
            end_date="2030-05-02",
        ),
    )
    assert rejected_rig.status_code == 422
    assert "inactive" in rejected_rig.json()["detail"].lower()

    project = masters.project(
        rig_id=active_rig["id"], customer_id=active_customer["id"]
    )
    client.patch(
        f"/api/v1/projects/{project['id']}",
        json={"is_active": False},
    )
    rejected_project = client.post(
        "/api/v1/activities",
        json=masters.activity_payload(
            rig=active_rig,
            project_id=project["id"],
            start_date="2030-05-01",
            end_date="2030-05-02",
        ),
    )
    assert rejected_project.status_code == 422
    assert "inactive" in rejected_project.json()["detail"].lower()

    company = masters.company(service_type_ids=[ml])
    client.patch(
        f"/api/v1/companies/{company['id']}",
        json={"is_active": False},
    )
    rejected_company = client.post(
        "/api/v1/activities",
        json=masters.activity_payload(
            rig=active_rig,
            company_id=company["id"],
            service_type_ids=[ml],
            start_date="2030-05-01",
            end_date="2030-05-02",
        ),
    )
    assert rejected_company.status_code == 422
    assert "inactive" in rejected_company.json()["detail"].lower()


def test_inactive_historical_links_remain_editable(client, masters):
    bootstrap = masters.bootstrap
    ml = next(
        item["id"]
        for item in bootstrap["service_types"]
        if item["code"] == "ML"
    )
    customer = masters.customer()
    rig = masters.rig(customer_id=customer["id"])
    project = masters.project(rig_id=rig["id"], customer_id=customer["id"])
    company = masters.company(service_type_ids=[ml])
    created = _create(
        client,
        masters,
        rig=rig,
        customer_id=customer["id"],
        project_id=project["id"],
        company_id=company["id"],
        service_type_ids=[ml],
        start_date="2030-06-01",
        end_date="2030-06-05",
    )

    for path, record_id in (
        ("customers", customer["id"]),
        ("rigs", rig["id"]),
        ("projects", project["id"]),
        ("companies", company["id"]),
    ):
        response = client.patch(
            f"/api/v1/{path}/{record_id}", json={"is_active": False}
        )
        assert response.status_code == 200, response.text

    edited = client.patch(
        f"/api/v1/activities/{created['id']}",
        json={
            "title": "Stage4 historical links preserved",
            "notes": "Editing retained inactive links",
            "start_date": "2030-06-02",
            "end_date": "2030-06-06",
        },
    )
    assert edited.status_code == 200, edited.text
    body = edited.json()
    assert body["customer_id"] == customer["id"]
    assert body["rig_id"] == rig["id"]
    assert body["project_id"] == project["id"]
    assert body["service_company_id"] == company["id"]
    assert body["rig"]["is_active"] is False
    assert body["customer"]["is_active"] is False
    assert body["project"]["is_active"] is False
    assert body["service_company"]["is_active"] is False


def test_update_refreshes_primary_company_and_counts_secondary_links(
    client, masters
):
    bootstrap = masters.bootstrap
    ml = next(
        item["id"] for item in bootstrap["service_types"] if item["code"] == "ML"
    )
    primary = masters.company(service_type_ids=[ml])
    secondary = masters.company(service_type_ids=[ml])
    customer = masters.customer()
    rig = masters.rig(customer_id=customer["id"])
    created = _create(
        client,
        masters,
        rig=rig,
        customer_id=customer["id"],
        company_id=primary["id"],
        service_type_ids=[ml],
        start_date="2030-07-01",
        end_date="2030-07-05",
    )
    updated = client.patch(
        f"/api/v1/activities/{created['id']}",
        json={
            "service_company_id": secondary["id"],
            "service_company_ids": [secondary["id"], primary["id"]],
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["service_company_id"] == secondary["id"]
    assert body["service_company"]["id"] == secondary["id"]
    assert {company["id"] for company in body["service_companies"]} == {
        primary["id"],
        secondary["id"],
    }

    # Secondary links count toward company activity totals and block deletion.
    companies = client.get("/api/v1/companies").json()
    primary_row = next(item for item in companies if item["id"] == primary["id"])
    secondary_row = next(
        item for item in companies if item["id"] == secondary["id"]
    )
    assert primary_row["activity_count"] >= 1
    assert secondary_row["activity_count"] >= 1
    blocked = client.delete(f"/api/v1/companies/{primary['id']}")
    assert blocked.status_code == 409, blocked.text


def test_manual_to_sourced_transition_replaces_manual_sync_status(
    client, masters
):
    bootstrap = masters.bootstrap
    ml = next(
        item["id"] for item in bootstrap["service_types"] if item["code"] == "ML"
    )
    sourced = next(
        item
        for item in bootstrap["source_systems"]
        if item["code"] != "MANUAL" and item["kind"] != "manual"
    )
    customer = masters.customer()
    rig = masters.rig(customer_id=customer["id"])
    created = _create(
        client,
        masters,
        rig=rig,
        customer_id=customer["id"],
        service_type_ids=[ml],
        start_date="2030-08-01",
        end_date="2030-08-05",
    )
    assert created["sync_status"] == "MANUAL"
    external_id = f"Stage4-src-{uuid.uuid4().hex[:8]}"
    transitioned = client.patch(
        f"/api/v1/activities/{created['id']}",
        json={
            "source_system_code": sourced["code"],
            "external_source_id": external_id,
            "last_synced_at": "2030-07-01T00:00:00+00:00",
        },
    )
    assert transitioned.status_code == 200, transitioned.text
    body = transitioned.json()
    assert body["source_system"]["code"] == sourced["code"]
    assert body["external_source_id"] == external_id
    assert body["sync_status"] == "SYNCED"
    assert body["sync_status"] != "MANUAL"

    # Without a sync timestamp the transition still leaves MANUAL behind.
    second = _create(
        client,
        masters,
        rig=rig,
        customer_id=customer["id"],
        service_type_ids=[ml],
        start_date="2030-08-10",
        end_date="2030-08-12",
    )
    pending = client.patch(
        f"/api/v1/activities/{second['id']}",
        json={
            "source_system_code": sourced["code"],
            "external_source_id": f"Stage4-src-{uuid.uuid4().hex[:8]}",
        },
    )
    assert pending.status_code == 200, pending.text
    assert pending.json()["sync_status"] == "PENDING_REVIEW"


def test_search_escapes_wildcards_and_covers_secondary_company_and_owner(
    client, masters
):
    bootstrap = masters.bootstrap
    ml = next(
        item["id"] for item in bootstrap["service_types"] if item["code"] == "ML"
    )
    primary = masters.company(service_type_ids=[ml], name=f"Stage4-A-{uuid.uuid4().hex[:6]}")
    secondary = masters.company(
        service_type_ids=[ml], name=f"Stage4-B-{uuid.uuid4().hex[:6]}"
    )
    owner = bootstrap["rig_owners"][0]
    customer = masters.customer()
    rig = masters.rig(customer_id=customer["id"], rig_owner_id=owner["id"])
    literal_title = f"Stage4 100%_literal-{uuid.uuid4().hex[:6]}"
    created = _create(
        client,
        masters,
        rig=rig,
        customer_id=customer["id"],
        company_id=primary["id"],
        service_type_ids=[ml],
        start_date="2030-09-01",
        end_date="2030-09-05",
        title=literal_title,
    )
    linked = client.patch(
        f"/api/v1/activities/{created['id']}",
        json={
            "service_company_ids": [primary["id"], secondary["id"]],
        },
    )
    assert linked.status_code == 200, linked.text

    percent = client.get("/api/v1/activities", params={"q": "%"}).json()
    assert [item["id"] for item in percent] == [created["id"]]
    underscore = client.get("/api/v1/activities", params={"q": "_"}).json()
    assert [item["id"] for item in underscore] == [created["id"]]
    by_secondary = client.get(
        "/api/v1/activities", params={"q": secondary["name"]}
    ).json()
    assert [item["id"] for item in by_secondary] == [created["id"]]
    by_owner = client.get(
        "/api/v1/activities", params={"q": owner["name"]}
    ).json()
    assert created["id"] in {item["id"] for item in by_owner}


def test_seeded_inactive_rig_activity_remains_editable(
    client, sample_activities
):
    bootstrap = client.get("/api/v1/bootstrap").json()
    ms1 = next(rig for rig in bootstrap["rigs"] if rig["code"] == "MS-1")
    assert ms1["is_active"] is False
    activity = next(
        item for item in sample_activities if item["rig_id"] == ms1["id"]
    )

    edited = client.patch(
        f"/api/v1/activities/{activity['id']}",
        json={"notes": "Stage4 historical MS-1 note edit"},
    )
    assert edited.status_code == 200, edited.text
    body = edited.json()
    assert body["rig_id"] == ms1["id"]
    assert body["customer_id"] == activity["customer_id"]
    assert body["project_id"] == activity["project_id"]
    assert body["rig"]["is_active"] is False

    # Restore the seeded note so existing tests see the original fixture.
    restored = client.patch(
        f"/api/v1/activities/{activity['id']}",
        json={"notes": activity["notes"]},
    )
    assert restored.status_code == 200, restored.text
