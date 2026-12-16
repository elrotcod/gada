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
