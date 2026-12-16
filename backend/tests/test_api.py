"""API and integration-foundation tests."""

from __future__ import annotations

from datetime import date


def test_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"


def test_bootstrap_contains_australia_sample(client):
    response = client.get("/api/v1/bootstrap")
    assert response.status_code == 200
    body = response.json()

    assert body["regions"]
    assert len(body["companies"]) == 10
    assert {c["name"] for c in body["companies"]} >= {
        "OFI",
        "SLB",
        "Halliburton",
        "Geolog",
        "Baker Hughes",
        "Weatherford",
        "NOV",
        "Expro",
        "TechnipFMC",
        "Saipem",
    }
    ofi = next(c for c in body["companies"] if c["code"] == "OFI")
    assert ofi["color"] == "#111827"
    assert ofi["accent_color"] == "#F2B705"
    assert {t["code"] for t in ofi["service_types"]} >= {"ML", "MWD"}
    assert body["rig_owners"]
    oceania = next(r for r in body["hierarchy"]["regions"] if r["code"] == "OC")
    australia = next(c for c in oceania["countries"] if c["code"] == "AU")
    assert australia["activity_count"] > 0
    assert any(c["code"] == "SAN" for c in australia["customers"])


def test_activity_list_has_company_consolidated_service_types(sample_activities):
    assert len(sample_activities) >= 16
    first = sample_activities[0]
    assert first["gad_activity_id"].startswith("GAD-")
    assert first["service_company"]["color"].startswith("#")
    assert first["service_types"]
    assert first["source_system"]["code"] in {"MANUAL", "ADI"}


def test_hierarchy_and_search_filters(client):
    scarborough = client.get("/api/v1/activities", params={"q": "Scarborough"})
    assert scarborough.status_code == 200
    assert len(scarborough.json()) == 2
    assert all("Scarborough" in item["title"] for item in scarborough.json())

    ofi = client.get("/api/v1/activities", params={"q": "OFI"})
    assert ofi.status_code == 200
    assert all(item["service_company"]["code"] == "OFI" for item in ofi.json())

    confirmed = client.get("/api/v1/activities", params={"status": "CONFIRMED"})
    assert confirmed.status_code == 200
    assert all(item["status"] == "CONFIRMED" for item in confirmed.json())

    start = (date(2027, 1, 1)).isoformat()
    end = (date(2027, 1, 31)).isoformat()
    overlap = client.get("/api/v1/activities", params={"start": start, "end": end})
    assert overlap.status_code == 200
    assert overlap.json()


def test_manual_activity_crud_and_validation(client, sample_activities):
    template = sample_activities[0]
    payload = {
        "title": "Test window",
        "region_id": template["region_id"],
        "country_id": template["country_id"],
        "customer_id": template["customer_id"],
        "rig_id": template["rig_id"],
        "project_id": template["project_id"],
        "service_company_id": template["service_company_id"],
        "service_type_ids": [t["id"] for t in template["service_types"]],
        "start_date": "2027-02-01",
        "end_date": "2027-02-10",
        "status": "PLANNED",
        "notes": "created by test",
    }
    created = client.post("/api/v1/activities", json=payload)
    assert created.status_code == 201, created.text
    body = created.json()
    activity_id = body["id"]
    assert body["source_system"]["code"] == "MANUAL"
    assert body["sync_status"] == "MANUAL"

    updated = client.patch(
        f"/api/v1/activities/{activity_id}",
        json={"end_date": "2027-02-12", "status": "CONFIRMED"},
    )
    assert updated.status_code == 200
    assert updated.json()["end_date"] == "2027-02-12"
    assert updated.json()["status"] == "CONFIRMED"

    bad = client.patch(
        f"/api/v1/activities/{activity_id}",
        json={"end_date": "2027-01-01"},
    )
    assert bad.status_code == 422
    assert "End date" in bad.json()["detail"]

    deleted = client.delete(f"/api/v1/activities/{activity_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/activities/{activity_id}").status_code == 404


def test_dimension_consistency_is_enforced(client, sample_activities):
    template = sample_activities[0]
    other = next(
        item for item in sample_activities if item["customer_id"] != template["customer_id"]
    )
    payload = {
        "title": "Mismatched dimensions",
        "region_id": template["region_id"],
        "country_id": template["country_id"],
        "customer_id": other["customer_id"],
        "rig_id": template["rig_id"],
        "project_id": template["project_id"],
        "service_company_id": template["service_company_id"],
        "service_type_ids": [t["id"] for t in template["service_types"]],
        "start_date": "2027-02-01",
        "end_date": "2027-02-10",
    }
    response = client.post("/api/v1/activities", json=payload)
    assert response.status_code == 422
    assert "does not match" in response.json()["detail"]


def test_service_type_must_be_offered_by_company(client, sample_activities):
    geolog = next(item for item in sample_activities if item["service_company"]["code"] == "GEOLOG")
    # Geolog does not offer DD, so find the DD service type from any activity.
    dd = next(
        t
        for item in sample_activities
        for t in item["service_types"]
        if t["code"] == "DD"
    )
    payload = {
        "title": "Unsupported service",
        "region_id": geolog["region_id"],
        "country_id": geolog["country_id"],
        "customer_id": geolog["customer_id"],
        "rig_id": geolog["rig_id"],
        "project_id": geolog["project_id"],
        "service_company_id": geolog["service_company_id"],
        "service_type_ids": [dd["id"]],
        "start_date": "2027-02-01",
        "end_date": "2027-02-10",
    }
    response = client.post("/api/v1/activities", json=payload)
    assert response.status_code == 422
    assert "does not offer" in response.json()["detail"]


def test_source_duplicate_prevention_and_override_tracking(client, sample_activities):
    adi = next(a for a in sample_activities if a["source_system"]["code"] == "ADI")
    duplicate = client.post(
        "/api/v1/activities",
        json={
            "title": "Duplicate ADI activity",
            "region_id": adi["region_id"],
            "country_id": adi["country_id"],
            "customer_id": adi["customer_id"],
            "rig_id": adi["rig_id"],
            "project_id": adi["project_id"],
            "service_company_id": adi["service_company_id"],
            "service_type_ids": [t["id"] for t in adi["service_types"]],
            "start_date": adi["start_date"],
            "end_date": adi["end_date"],
            "source_system_code": "ADI",
            "external_source_id": adi["external_source_id"],
        },
    )
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"]

    updated = client.patch(
        f"/api/v1/activities/{adi['id']}",
        json={"notes": "Local operations verified this note"},
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["sync_status"] == "OVERRIDDEN"
    assert body["is_manually_verified"] is True
    assert body["field_override_count"] >= 1

    overrides = client.get(f"/api/v1/activities/{adi['id']}/overrides")
    assert overrides.status_code == 200
    rows = overrides.json()
    override = next(row for row in rows if row["field_name"] == "notes")
    assert override["source_value"] == "ADI reported ML coverage"
    assert override["override_value"] == "Local operations verified this note"


def test_incoming_queue_detects_existing_source_key(client):
    response = client.post(
        "/api/v1/integrations/incoming",
        json={
            "source_system_code": "ADI",
            "external_source_id": "ADI-DEMO-1002",
            "payload": {"title": "Updated from ADI"},
            "source_version": "test-1",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "PENDING"
    assert body["duplicate_detected"] is True
    assert body["duplicate_of_activity_id"] is not None

    # Identical pending event is idempotent.
    second = client.post(
        "/api/v1/integrations/incoming",
        json={
            "source_system_code": "ADI",
            "external_source_id": "ADI-DEMO-1002",
            "payload": {"title": "Updated from ADI"},
            "source_version": "test-1",
        },
    )
    assert second.status_code == 201
    assert second.json()["id"] == body["id"]

    listed = client.get("/api/v1/integrations/incoming")
    assert listed.status_code == 200
    assert any(item["id"] == body["id"] for item in listed.json())


def test_company_directory_crud_and_colour_configuration(client):
    service_types = client.get("/api/v1/service-types").json()
    ml = next(t for t in service_types if t["code"] == "ML")

    created = client.post(
        "/api/v1/companies",
        json={
            "name": "Test Energy Services",
            "color": "#123456",
            "accent_color": "#ABCDEF",
            "service_type_ids": [ml["id"]],
        },
    )
    assert created.status_code == 201, created.text
    company = created.json()
    assert company["code"] == "TEST-ENERGY-SERVICES"
    assert company["color"] == "#123456"

    updated = client.patch(
        f"/api/v1/companies/{company['id']}",
        json={"color": "#654321"},
    )
    assert updated.status_code == 200
    assert updated.json()["color"] == "#654321"

    removed = client.delete(f"/api/v1/companies/{company['id']}")
    assert removed.status_code == 204


def test_company_with_activities_cannot_be_deleted(client, sample_activities):
    company_id = sample_activities[0]["service_company_id"]
    response = client.delete(f"/api/v1/companies/{company_id}")
    assert response.status_code == 409
    assert "Deactivate" in response.json()["detail"]


def test_integration_api_key_is_enforced_when_configured(client):
    from app.config import settings

    settings.integration_api_key = "test-secret"
    try:
        denied = client.get("/api/v1/integrations/incoming")
        assert denied.status_code == 401
        allowed = client.get(
            "/api/v1/integrations/incoming",
            headers={"X-API-Key": "test-secret"},
        )
        assert allowed.status_code == 200
    finally:
        settings.integration_api_key = ""


def test_master_directories_contain_verified_australia_data(client):
    owners = client.get("/api/v1/rig-owners").json()
    owner_codes = {owner["code"] for owner in owners}
    assert {"NOBLE", "TRANSOCEAN", "VALARIS", "ENSIGN", "VENTIA"} <= owner_codes
    noble = next(owner for owner in owners if owner["code"] == "NOBLE")
    assert noble["verification_status"] == "VERIFIED"
    assert noble["source_url"]

    customers = client.get("/api/v1/customers").json()
    customer_codes = {customer["code"] for customer in customers}
    assert {"SAN", "WDS", "BPT", "INPEX", "SHELL", "COOPER"} <= customer_codes
    santos = next(customer for customer in customers if customer["code"] == "SAN")
    assert santos["verification_status"] == "VERIFIED"

    rigs = client.get("/api/v1/rigs").json()
    by_code = {rig["code"]: rig for rig in rigs}
    deliverer = by_code["ND-DELIVERER"]
    assert deliverer["verification_status"] == "VERIFIED"
    assert deliverer["rig_owner"]["code"] == "NOBLE"
    assert deliverer["customer_id"] is not None
    assert deliverer["source_url"]
    skyros = by_code["TO-SKYROS"]
    assert skyros["customer_id"] is None
    assert skyros["verification_status"] == "VERIFIED"
    sample = by_code["WF-826"]
    assert sample["verification_status"] == "UNVERIFIED"

    search = client.get("/api/v1/rigs", params={"q": "Deliverer"}).json()
    assert [rig["code"] for rig in search] == ["ND-DELIVERER"]


def test_master_quick_add_preventing_duplicates(client):
    bootstrap = client.get("/api/v1/bootstrap").json()
    australia = next(c for c in bootstrap["countries"] if c["code"] == "AU")

    owner = client.post(
        "/api/v1/rig-owners",
        json={
            "name": "Test Contractor",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert owner.status_code == 201, owner.text
    assert owner.json()["code"] == "TEST-CONTRACTOR"

    duplicate_owner = client.post(
        "/api/v1/rig-owners",
        json={
            "name": "test contractor",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert duplicate_owner.status_code == 409
    assert "already exists" in duplicate_owner.json()["detail"]

    customer = client.post(
        "/api/v1/customers",
        json={
            "name": "Test Operator",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert customer.status_code == 201, customer.text

    duplicate_customer = client.post(
        "/api/v1/customers",
        json={
            "name": "Test Operator",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert duplicate_customer.status_code == 409

    rig = client.post(
        "/api/v1/rigs",
        json={
            "name": "Test Rig 1",
            "country_id": australia["id"],
            "rig_owner_id": owner.json()["id"],
            "customer_id": customer.json()["id"],
            "rig_type": "Land",
            "verification_status": "UNVERIFIED",
        },
    )
    assert rig.status_code == 201, rig.text
    assert rig.json()["rig_owner"]["code"] == "TEST-CONTRACTOR"

    duplicate_rig = client.post(
        "/api/v1/rigs",
        json={
            "name": "test rig 1",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert duplicate_rig.status_code == 409


def test_activity_supports_multiple_service_companies(client):
    bootstrap = client.get("/api/v1/bootstrap").json()
    rig = next(rig for rig in bootstrap["rigs"] if rig["code"] == "TO-SKYROS")
    slb = next(c for c in bootstrap["companies"] if c["code"] == "SLB")
    weatherford = next(
        c for c in bootstrap["companies"] if c["code"] == "WEATHERFORD"
    )
    dd = next(t for t in bootstrap["service_types"] if t["code"] == "DD")
    completions = next(
        t for t in bootstrap["service_types"] if t["code"] == "COMPLETIONS"
    )

    payload = {
        "title": "Multi-company subsea campaign",
        "region_id": rig["country_id"]
        and next(
            country["region_id"]
            for country in bootstrap["countries"]
            if country["id"] == rig["country_id"]
        ),
        "country_id": rig["country_id"],
        "rig_id": rig["id"],
        "service_company_id": slb["id"],
        "service_company_ids": [slb["id"], weatherford["id"]],
        "service_type_ids": [dd["id"], completions["id"]],
        "start_date": "2027-03-01",
        "end_date": "2027-03-20",
        "status": "PLANNED",
    }
    created = client.post("/api/v1/activities", json=payload)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["service_company"]["code"] == "SLB"
    assert {company["code"] for company in body["service_companies"]} == {
        "SLB",
        "WEATHERFORD",
    }
    assert body["customer_id"] is None
    assert body["project_id"] is None

    filtered = client.get(
        "/api/v1/activities", params={"company_id": weatherford["id"]}
    )
    assert any(item["id"] == body["id"] for item in filtered.json())

    updated = client.patch(
        f"/api/v1/activities/{body['id']}",
        json={
            "service_company_id": slb["id"],
            "service_company_ids": [slb["id"]],
            "service_type_ids": [dd["id"]],
        },
    )
    assert updated.status_code == 200, updated.text
    assert {c["code"] for c in updated.json()["service_companies"]} == {"SLB"}

    removed = client.delete(f"/api/v1/activities/{body['id']}")
    assert removed.status_code == 204


def test_existing_unoffered_service_type_remains_editable(client, sample_activities):
    bootstrap = client.get("/api/v1/bootstrap").json()
    companies = {company["id"]: company for company in bootstrap["companies"]}

    target = None
    offered: set[int] = set()
    for activity in sample_activities:
        activity_offered = {
            service_type["id"]
            for company_ref in activity["service_companies"]
            for service_type in companies[company_ref["id"]]["service_types"]
        }
        if any(
            service_type["id"] not in activity_offered
            for service_type in activity["service_types"]
        ):
            target = activity
            offered = activity_offered
            break
    assert target is not None, "expected a seeded activity with a retained type"

    payload = {
        "title": target["title"],
        "region_id": target["region_id"],
        "country_id": target["country_id"],
        "customer_id": target["customer_id"],
        "rig_id": target["rig_id"],
        "project_id": target["project_id"],
        "service_company_id": target["service_company_id"],
        "service_company_ids": [c["id"] for c in target["service_companies"]],
        "service_type_ids": [t["id"] for t in target["service_types"]],
        "start_date": target["start_date"],
        "end_date": target["end_date"],
        "status": target["status"],
        "notes": target["notes"],
        "source_system_code": target["source_system"]["code"],
        "external_source_id": target["external_source_id"],
    }
    saved = client.patch(f"/api/v1/activities/{target['id']}", json=payload)
    assert saved.status_code == 200, saved.text
    assert {t["code"] for t in saved.json()["service_types"]} == {
        t["code"] for t in target["service_types"]
    }

    retained_ids = payload["service_type_ids"]
    new_unoffered = next(
        t
        for t in bootstrap["service_types"]
        if t["id"] not in offered and t["id"] not in retained_ids
    )
    rejected = client.patch(
        f"/api/v1/activities/{target['id']}",
        json={"service_type_ids": [*retained_ids, new_unoffered["id"]]},
    )
    assert rejected.status_code == 422
    assert "does not offer" in rejected.json()["detail"]


def test_update_preserves_primary_service_company(client):
    bootstrap = client.get("/api/v1/bootstrap").json()
    rig = next(item for item in bootstrap["rigs"] if item["code"] == "TO-SKYROS")
    country = next(
        item for item in bootstrap["countries"] if item["id"] == rig["country_id"]
    )
    slb = next(c for c in bootstrap["companies"] if c["code"] == "SLB")
    weatherford = next(
        c for c in bootstrap["companies"] if c["code"] == "WEATHERFORD"
    )
    mwd = next(t for t in bootstrap["service_types"] if t["code"] == "MWD")

    created = client.post(
        "/api/v1/activities",
        json={
            "title": "Primary company preservation test",
            "region_id": country["region_id"],
            "country_id": rig["country_id"],
            "rig_id": rig["id"],
            "service_company_id": weatherford["id"],
            "service_company_ids": [slb["id"], weatherford["id"]],
            "service_type_ids": [mwd["id"]],
            "start_date": "2027-04-01",
            "end_date": "2027-04-10",
            "status": "PLANNED",
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["service_company_id"] == weatherford["id"]

    reloaded = client.get(f"/api/v1/activities/{body['id']}").json()
    assert reloaded["service_company_id"] == weatherford["id"]
    # After reload the relationship is ordered by sort_order, so SLB (20)
    # precedes Weatherford (60) even though Weatherford is primary.
    assert reloaded["service_companies"][0]["code"] == "SLB"

    saved = client.patch(
        f"/api/v1/activities/{body['id']}",
        json={
            "notes": "edited after reload",
            "service_company_id": reloaded["service_company_id"],
            "service_company_ids": [
                c["id"] for c in reloaded["service_companies"]
            ],
            "service_type_ids": [t["id"] for t in reloaded["service_types"]],
        },
    )
    assert saved.status_code == 200, saved.text
    after = saved.json()
    assert after["service_company_id"] == weatherford["id"]
    assert {c["code"] for c in after["service_companies"]} == {
        "SLB",
        "WEATHERFORD",
    }

    omitted = client.patch(
        f"/api/v1/activities/{body['id']}",
        json={"service_company_ids": [slb["id"], weatherford["id"]]},
    )
    assert omitted.status_code == 200, omitted.text
    assert omitted.json()["service_company_id"] == weatherford["id"]

    assert client.delete(f"/api/v1/activities/{body['id']}").status_code == 204


def test_customer_directory_update_and_duplicate_guard(client):
    bootstrap = client.get("/api/v1/bootstrap").json()
    australia = next(c for c in bootstrap["countries"] if c["code"] == "AU")
    other_country = next(
        c for c in bootstrap["countries"] if c["id"] != australia["id"]
    )

    created = client.post(
        "/api/v1/customers",
        json={
            "name": "UX Operator",
            "code": "UX-OP",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert created.status_code == 201, created.text
    customer = created.json()
    assert customer["is_active"] is True

    updated = client.patch(
        f"/api/v1/customers/{customer['id']}",
        json={
            "name": "UX Operator Updated",
            "code": "UX-OP-2",
            "website": "https://ux-operator.example",
            "source_url": "https://ux-operator.example/about",
            "verification_status": "VERIFIED",
            "notes": "Updated through directory management",
            "is_active": False,
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["name"] == "UX Operator Updated"
    assert body["code"] == "UX-OP-2"
    assert body["verification_status"] == "VERIFIED"
    assert body["is_active"] is False

    second = client.post(
        "/api/v1/customers",
        json={
            "name": "UX Operator Two",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert second.status_code == 201, second.text

    duplicate_name = client.patch(
        f"/api/v1/customers/{second.json()['id']}",
        json={"name": "ux operator updated"},
    )
    assert duplicate_name.status_code == 409
    duplicate_code = client.patch(
        f"/api/v1/customers/{second.json()['id']}",
        json={"code": "ux-op-2"},
    )
    assert duplicate_code.status_code == 409
    duplicate_create = client.post(
        "/api/v1/customers",
        json={
            "name": "ux operator updated",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert duplicate_create.status_code == 409

    linked_id = next(
        rig["customer_id"]
        for rig in bootstrap["rigs"]
        if rig["customer_id"] is not None
    )
    blocked = client.patch(
        f"/api/v1/customers/{linked_id}",
        json={"country_id": other_country["id"]},
    )
    assert blocked.status_code == 409
    assert "country cannot be changed" in blocked.json()["detail"]


def test_rig_directory_update_and_relationship_guards(client, sample_activities):
    bootstrap = client.get("/api/v1/bootstrap").json()
    australia = next(c for c in bootstrap["countries"] if c["code"] == "AU")
    owner = bootstrap["rig_owners"][0]
    customer = next(
        item
        for item in bootstrap["customers"]
        if item["country_id"] == australia["id"]
    )
    other_country = next(
        c for c in bootstrap["countries"] if c["id"] != australia["id"]
    )

    created = client.post(
        "/api/v1/rigs",
        json={
            "name": "UX Rig",
            "code": "UX-RIG",
            "country_id": australia["id"],
            "customer_id": customer["id"],
            "rig_owner_id": owner["id"],
            "rig_type": "Land",
            "verification_status": "UNVERIFIED",
        },
    )
    assert created.status_code == 201, created.text
    rig = created.json()

    updated = client.patch(
        f"/api/v1/rigs/{rig['id']}",
        json={
            "name": "UX Rig Updated",
            "code": "UX-RIG-2",
            "rig_type": "Jack-up",
            "contractor": owner["name"],
            "location": "Offshore Western Australia",
            "water_depth_ft": 300,
            "is_active": False,
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["name"] == "UX Rig Updated"
    assert body["code"] == "UX-RIG-2"
    assert body["rig_type"] == "Jack-up"
    assert body["water_depth_ft"] == 300
    assert body["rig_owner"]["code"] == owner["code"]
    assert body["is_active"] is False

    second = client.post(
        "/api/v1/rigs",
        json={
            "name": "UX Rig Two",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert second.status_code == 201, second.text

    duplicate_name = client.patch(
        f"/api/v1/rigs/{second.json()['id']}",
        json={"name": "ux rig updated"},
    )
    assert duplicate_name.status_code == 409
    duplicate_code = client.patch(
        f"/api/v1/rigs/{second.json()['id']}",
        json={"code": "ux-rig-2"},
    )
    assert duplicate_code.status_code == 409
    duplicate_create = client.post(
        "/api/v1/rigs",
        json={
            "name": "ux rig updated",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert duplicate_create.status_code == 409

    linked_rig = next(
        item
        for item in bootstrap["rigs"]
        if any(activity["rig_id"] == item["id"] for activity in sample_activities)
    )
    blocked_country = client.patch(
        f"/api/v1/rigs/{linked_rig['id']}",
        json={"country_id": other_country["id"], "customer_id": None},
    )
    assert blocked_country.status_code == 409
    assert "linked projects or activities" in blocked_country.json()["detail"]


def test_project_directory_update_and_duplicate_guard(client, sample_activities):
    bootstrap = client.get("/api/v1/bootstrap").json()
    australia = next(c for c in bootstrap["countries"] if c["code"] == "AU")
    rig = next(
        item
        for item in bootstrap["rigs"]
        if item["country_id"] == australia["id"] and item["customer_id"] is not None
    )
    customer = next(item for item in bootstrap["customers"] if item["id"] == rig["customer_id"])

    created = client.post(
        "/api/v1/projects",
        json={
            "name": "UX Project",
            "code": "UX-PROJ",
            "rig_id": rig["id"],
            "customer_id": customer["id"],
            "description": "Initial scope",
        },
    )
    assert created.status_code == 201, created.text
    project = created.json()
    assert project["description"] == "Initial scope"
    assert project["is_active"] is True

    updated = client.patch(
        f"/api/v1/projects/{project['id']}",
        json={
            "name": "UX Project Updated",
            "code": "UX-PROJ-2",
            "description": "Updated scope",
            "is_active": False,
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["name"] == "UX Project Updated"
    assert body["code"] == "UX-PROJ-2"
    assert body["description"] == "Updated scope"
    assert body["is_active"] is False

    second = client.post(
        "/api/v1/projects",
        json={
            "name": "UX Project Two",
            "rig_id": rig["id"],
            "customer_id": customer["id"],
        },
    )
    assert second.status_code == 201, second.text

    duplicate_name = client.patch(
        f"/api/v1/projects/{second.json()['id']}",
        json={"name": "ux project updated"},
    )
    assert duplicate_name.status_code == 409
    duplicate_code = client.patch(
        f"/api/v1/projects/{second.json()['id']}",
        json={"code": "ux-proj-2"},
    )
    assert duplicate_code.status_code == 409
    duplicate_create = client.post(
        "/api/v1/projects",
        json={
            "name": "ux project updated",
            "rig_id": rig["id"],
            "customer_id": customer["id"],
        },
    )
    assert duplicate_create.status_code == 409

    other_customer = client.post(
        "/api/v1/customers",
        json={
            "name": "UX Mismatch Operator",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert other_customer.status_code == 201, other_customer.text
    mismatch = client.post(
        "/api/v1/projects",
        json={
            "name": "UX Project Mismatch",
            "rig_id": rig["id"],
            "customer_id": other_customer.json()["id"],
        },
    )
    assert mismatch.status_code == 422
    assert "must match" in mismatch.json()["detail"]

    activity = next(
        item for item in sample_activities if item["project_id"] is not None
    )
    project_with_activity = next(
        item for item in bootstrap["projects"] if item["id"] == activity["project_id"]
    )
    new_rig = client.post(
        "/api/v1/rigs",
        json={
            "name": "UX Project Guard Rig",
            "country_id": australia["id"],
            "customer_id": project_with_activity["customer_id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert new_rig.status_code == 201, new_rig.text
    blocked = client.patch(
        f"/api/v1/projects/{project_with_activity['id']}",
        json={"rig_id": new_rig.json()["id"]},
    )
    assert blocked.status_code == 409
    assert "activity windows" in blocked.json()["detail"]


def test_activity_links_can_be_changed_and_reloaded(client):
    bootstrap = client.get("/api/v1/bootstrap").json()
    australia = next(c for c in bootstrap["countries"] if c["code"] == "AU")
    ofi = next(c for c in bootstrap["companies"] if c["code"] == "OFI")
    ml = next(t for t in bootstrap["service_types"] if t["code"] == "ML")

    customer_a = client.post(
        "/api/v1/customers",
        json={
            "name": "UX Activity Customer A",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    customer_b = client.post(
        "/api/v1/customers",
        json={
            "name": "UX Activity Customer B",
            "country_id": australia["id"],
            "verification_status": "UNVERIFIED",
        },
    )
    assert customer_a.status_code == 201 and customer_b.status_code == 201
    a_id, b_id = customer_a.json()["id"], customer_b.json()["id"]

    rig_a = client.post(
        "/api/v1/rigs",
        json={
            "name": "UX Activity Rig A",
            "country_id": australia["id"],
            "customer_id": a_id,
            "verification_status": "UNVERIFIED",
        },
    )
    rig_b = client.post(
        "/api/v1/rigs",
        json={
            "name": "UX Activity Rig B",
            "country_id": australia["id"],
            "customer_id": b_id,
            "verification_status": "UNVERIFIED",
        },
    )
    assert rig_a.status_code == 201 and rig_b.status_code == 201
    rig_a_id, rig_b_id = rig_a.json()["id"], rig_b.json()["id"]

    project_a = client.post(
        "/api/v1/projects",
        json={
            "name": "UX Activity Project A",
            "rig_id": rig_a_id,
            "customer_id": a_id,
        },
    )
    project_b = client.post(
        "/api/v1/projects",
        json={
            "name": "UX Activity Project B",
            "rig_id": rig_b_id,
            "customer_id": b_id,
        },
    )
    assert project_a.status_code == 201 and project_b.status_code == 201

    created = client.post(
        "/api/v1/activities",
        json={
            "title": "UX activity link editing",
            "region_id": australia["region_id"],
            "country_id": australia["id"],
            "customer_id": a_id,
            "rig_id": rig_a_id,
            "project_id": project_a.json()["id"],
            "service_company_id": ofi["id"],
            "service_company_ids": [ofi["id"]],
            "service_type_ids": [ml["id"]],
            "start_date": "2027-05-01",
            "end_date": "2027-05-10",
            "status": "PLANNED",
        },
    )
    assert created.status_code == 201, created.text
    activity_id = created.json()["id"]

    changed = client.patch(
        f"/api/v1/activities/{activity_id}",
        json={
            "customer_id": b_id,
            "rig_id": rig_b_id,
            "project_id": project_b.json()["id"],
        },
    )
    assert changed.status_code == 200, changed.text
    body = changed.json()
    assert body["customer_id"] == b_id
    assert body["customer"]["name"] == "UX Activity Customer B"
    assert body["rig_id"] == rig_b_id
    assert body["rig"]["id"] == rig_b_id
    assert body["project_id"] == project_b.json()["id"]
    assert body["project"]["name"] == "UX Activity Project B"

    reloaded = client.get(f"/api/v1/activities/{activity_id}").json()
    assert reloaded["customer_id"] == b_id
    assert reloaded["rig_id"] == rig_b_id
    assert reloaded["project_id"] == project_b.json()["id"]
    assert client.delete(f"/api/v1/activities/{activity_id}").status_code == 204
