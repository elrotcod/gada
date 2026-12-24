"""Shared report dataset and real-record PDF/XLSX export tests."""

from __future__ import annotations

import io

from openpyxl import load_workbook

XLSX_MEDIA_TYPE = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)


def test_report_dataset_uses_same_unique_records_across_four_groupings(client):
    activities = client.get("/api/v1/activities").json()
    unique_ids = {item["id"] for item in activities}
    assert len(unique_ids) > 0

    for group_by in ("service_company", "clients", "rigs", "country"):
        response = client.get(
            "/api/v1/reports/activities", params={"group_by": group_by}
        )
        assert response.status_code == 200, response.text
        dataset = response.json()
        assert dataset["group_by"] == group_by
        assert dataset["totals"]["activity_count"] == len(unique_ids)
        assert {item["id"] for item in dataset["activities"]} == unique_ids
        group_activity_ids = {
            row["id"] for group in dataset["groups"] for row in group["activities"]
        }
        assert group_activity_ids == unique_ids
        assert dataset["period_start"] <= dataset["period_end"]
        assert dataset["months"]
        note_lower = dataset["data_note"].lower()
        assert "not confirmed" in note_lower
        assert "illustrative sample" in note_lower
        assert "unverified" in note_lower

        grouped_rows = [row for group in dataset["groups"] for row in group["activities"]]
        for row in grouped_rows:
            assert row["gad_activity_id"]
            assert row["source_system"]
            assert row["sync_status"]
            # Well is absent from the data model and must never be invented.
            assert row["well"] == "Not recorded"


def test_report_bar_colours_follow_gantt_grouping_semantics(client):
    by_company = client.get(
        "/api/v1/reports/activities",
        params={"group_by": "service_company"},
    ).json()
    for group in by_company["groups"]:
        for row in group["activities"]:
            # In service-company view a group bar uses that company's colour.
            assert row["bar_color"] == group["color"]
            assert row["bar_accent"] == group["accent_color"]

    for group_by in ("clients", "rigs", "country"):
        dataset = client.get(
            "/api/v1/reports/activities",
            params={"group_by": group_by},
        ).json()
        for group in dataset["groups"]:
            for row in group["activities"]:
                # Other groupings keep each Activity's own primary company
                # colour, matching the Gantt workspace bars.
                assert row["bar_color"] == row["primary_company_color"]
                assert row["bar_accent"] == row["primary_company_accent"]


def test_report_service_company_roles_and_rig_metadata_are_preserved(client):
    dataset = client.get(
        "/api/v1/reports/activities",
        params={"group_by": "service_company"},
    ).json()
    role_rows = [
        row for group in dataset["groups"] for row in group["activities"]
    ]
    assert all(row["role"] in ("Primary", "Secondary") for row in role_rows)
    # Every bar keeps the primary company role information on its record.
    assert any(row["role"] == "Primary" for row in role_rows)

    rigs = client.get(
        "/api/v1/reports/activities", params={"group_by": "rigs"}
    ).json()
    rig_rows = [row for group in rigs["groups"] for row in group["activities"]]
    assert rig_rows
    for group in rigs["groups"]:
        assert "Well: not recorded" in group["meta"]
    assert any(row["rig_owner"] or row["rig_contractor"] or row["rig_type"] for row in rig_rows)


def test_report_filters_and_period_are_applied_server_side(client):
    activities = client.get("/api/v1/activities").json()
    first = activities[0]
    by_status = client.get(
        "/api/v1/reports/activities",
        params={"status": first["status"], "group_by": "clients"},
    )
    assert by_status.status_code == 200
    status_dataset = by_status.json()
    assert all(
        row["status"] == first["status"] for row in status_dataset["activities"]
    )

    filtered = client.get(
        "/api/v1/reports/activities",
        params={
            "group_by": "country",
            "q": first["gad_activity_id"],
        },
    ).json()
    assert [row["id"] for row in filtered["activities"]] == [first["id"]]
    assert filtered["period_start"] <= first["start_date"]
    assert filtered["period_end"] >= first["end_date"]

    explicit_period = client.get(
        "/api/v1/reports/activities",
        params={
            "group_by": "country",
            "start": "2027-01-01",
            "end": "2027-12-31",
        },
    )
    assert explicit_period.status_code == 200
    period_dataset = explicit_period.json()
    assert period_dataset["period_start"] == "2027-01-01"
    assert period_dataset["period_end"] == "2027-12-31"
    assert period_dataset["months"][0]["key"] == "2027-01"
    assert period_dataset["months"][-1]["key"] == "2027-12"

    invalid = client.get(
        "/api/v1/reports/activities",
        params={"start": "2027-12-31", "end": "2027-01-01"},
    )
    assert invalid.status_code == 422


def test_report_export_pdf_is_a3_landscape_with_real_record_content(client):
    activities = client.get("/api/v1/activities").json()
    activity = activities[0]
    response = client.get(
        "/api/v1/reports/activities/export",
        params={
            "format": "pdf",
            "group_by": "service_company",
            "q": activity["gad_activity_id"],
        },
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/pdf")
    assert ".pdf" in response.headers["content-disposition"]
    content = response.content
    assert content.startswith(b"%PDF")
    # A3 landscape: 1190.55 x 841.89 points.
    assert b"/MediaBox [ 0 0 1190" in content or b"1190.55 841.89" in content
    text = content.decode("latin-1", errors="ignore")
    assert "GADA Activity Plan Report" in text
    assert activity["gad_activity_id"] in text
    assert "By Service Company" in text
    assert "Not manually verified" in text or "Locally verified" in text


def test_report_export_exposes_content_disposition_to_browser_clients(client):
    response = client.get(
        "/api/v1/reports/activities/export",
        params={"format": "pdf", "group_by": "rigs"},
        headers={"Origin": "http://127.0.0.1:4173"},
    )
    assert response.status_code == 200, response.text
    exposed = response.headers.get("access-control-expose-headers", "")
    assert "content-disposition" in exposed.lower()


def test_report_export_xlsx_contains_structured_real_record_workbook(client):
    activities = client.get("/api/v1/activities").json()
    activity = next(
        item
        for item in activities
        if item["start_date"] <= "2027-12-31" and item["end_date"] >= "2027-01-01"
    )
    response = client.get(
        "/api/v1/reports/activities/export",
        params={
            "format": "xlsx",
            "group_by": "rigs",
            "start": "2027-01-01",
            "end": "2027-12-31",
        },
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == XLSX_MEDIA_TYPE
    assert ".xlsx" in response.headers["content-disposition"]
    workbook = load_workbook(io.BytesIO(response.content), data_only=True)
    assert {"Summary", "Gantt Data", "Activities", "Monthly Timeline"} <= set(
        workbook.sheetnames
    )

    summary = workbook["Summary"]
    summary_values = [
        cell.value
        for row in summary.iter_rows()
        for cell in row
        if cell.value is not None
    ]
    assert "GADA Activity Plan Report" in summary_values
    assert "By Rigs" in summary_values
    assert any(
        isinstance(value, str)
        and "not confirmed" in value.lower()
        for value in summary_values
    )

    activities_sheet = workbook["Activities"]
    headers = [cell.value for cell in activities_sheet[1]]
    assert "GAD Activity ID" in headers
    assert "Well" in headers
    assert "Primary company" in headers
    assert "Secondary companies" in headers
    assert "Source system" in headers
    assert "Sync status" in headers
    assert "Locally verified" in headers
    id_column = headers.index("GAD Activity ID") + 1
    well_column = headers.index("Well") + 1
    exported_ids = {
        row[id_column - 1].value
        for row in activities_sheet.iter_rows(min_row=2)
        if row[id_column - 1].value
    }
    assert activity["gad_activity_id"] in exported_ids
    for row in activities_sheet.iter_rows(min_row=2):
        assert row[well_column - 1].value == "Not recorded"

    gantt_sheet = workbook["Gantt Data"]
    gantt_headers = [cell.value for cell in gantt_sheet[1]]
    assert "Group label" in gantt_headers
    assert "Group metadata" in gantt_headers
    group_meta_column = gantt_headers.index("Group metadata") + 1
    metas = [
        row[group_meta_column - 1].value
        for row in gantt_sheet.iter_rows(min_row=2)
        if row[group_meta_column - 1].value
    ]
    assert any("Well: not recorded" in str(meta) for meta in metas)

    timeline = workbook["Monthly Timeline"]
    month_headers = [
        cell.value
        for cell in timeline[1]
        if isinstance(cell.value, str)
        and cell.value[:3] in {
            "Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
        }
    ]
    assert month_headers[0] == "Jan 2027"
    assert month_headers[-1] == "Dec 2027"


def test_report_dataset_and_exports_label_illustrative_unverified_records(client):
    dataset = client.get(
        "/api/v1/reports/activities",
        params={"group_by": "rigs"},
    ).json()
    adi_rows = [
        row for row in dataset["activities"] if row["source_system_code"] == "ADI"
    ]
    sample_rows = [
        row
        for row in dataset["activities"]
        if row["source_system_code"] == "SAMPLE"
    ]
    assert len(adi_rows) == 2
    assert len(sample_rows) == 14
    assert all(row["source_system"] == "Illustrative sample data" for row in sample_rows)
    for row in adi_rows:
        assert row["status"] == "PROPOSED"
        assert "unverified" in (row["source_status"] or "").lower()
        assert row["source_url"] is None
    assert all(row["status"] != "CONFIRMED" for row in dataset["activities"])

    pdf = client.get(
        "/api/v1/reports/activities/export",
        params={"format": "pdf", "group_by": "rigs"},
    )
    assert pdf.status_code == 200, pdf.text
    pdf_text = pdf.content.decode("latin-1", errors="ignore")
    assert "Illustrative sample data" in pdf_text
    assert "Not manually verified" in pdf_text or "Locally verified" in pdf_text
    assert "Verified against Santos" not in pdf_text

    xlsx = client.get(
        "/api/v1/reports/activities/export",
        params={"format": "xlsx", "group_by": "rigs"},
    )
    assert xlsx.status_code == 200, xlsx.text
    workbook = load_workbook(io.BytesIO(xlsx.content), data_only=True)
    values = [
        cell.value
        for sheet in workbook.worksheets
        for row in sheet.iter_rows()
        for cell in row
        if cell.value is not None
    ]
    assert "Illustrative sample data" in values
    assert "Illustrative sample — unverified" in values

    activities_sheet = workbook["Activities"]
    headers = [cell.value for cell in activities_sheet[1]]
    source_column = headers.index("Source system")
    status_column = headers.index("Status")
    verified_column = headers.index("Locally verified")
    exported_rows = list(activities_sheet.iter_rows(min_row=2))
    assert all(row[status_column].value != "Confirmed" for row in exported_rows)
    sample_export_rows = [
        row for row in exported_rows if row[source_column].value == "Illustrative sample data"
    ]
    assert len(sample_export_rows) == 14
    assert all(row[verified_column].value == "No" for row in sample_export_rows)
    assert not any(
        isinstance(value, str)
        and "verified against santos" in value.lower()
        for value in values
    )
