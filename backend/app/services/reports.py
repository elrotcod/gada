"""Shared Activity report dataset, A3 landscape PDF and structured XLSX output.

Both export formats are rendered from the same server-built dataset so the
unique Activity count, grouping and record details always agree with the
Gantt workspace filters.
"""

from __future__ import annotations

import io
from datetime import date, datetime, timezone
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from sqlalchemy.orm import Session

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.enums import ActivityStatus, SyncStatus
from app.models import (
    ActivityWindow,
    Country,
    Customer,
    Project,
    Region,
    Rig,
    ServiceCompany,
)
from app.models.companies import ServiceType
from app.services.activities import list_activities
from app.services.errors import ValidationError

GROUP_BY_LABELS = {
    "service_company": "By Service Company",
    "clients": "By Clients",
    "rigs": "By Rigs",
    "country": "By Country",
}

STATUS_COLORS = {
    ActivityStatus.CONFIRMED: "#15803d",
    ActivityStatus.PLANNED: "#1d4ed8",
    ActivityStatus.PROPOSED: "#b45309",
    ActivityStatus.WATCHLIST: "#7e22ce",
}

STATUS_LABELS = {
    ActivityStatus.CONFIRMED: "Confirmed",
    ActivityStatus.PLANNED: "Planned",
    ActivityStatus.PROPOSED: "Proposed",
    ActivityStatus.WATCHLIST: "Watchlist",
}

SYNC_LABELS = {
    SyncStatus.MANUAL: "Manual entry",
    SyncStatus.SYNCED: "Synced",
    SyncStatus.PENDING_REVIEW: "Pending review",
    SyncStatus.OVERRIDDEN: "Overridden locally",
    SyncStatus.CONFLICT: "Conflict",
    SyncStatus.STALE: "Stale",
    SyncStatus.ERROR: "Sync error",
}

VERIFICATION_LABELS = {
    "VERIFIED": "Verified",
    "PARTIALLY_VERIFIED": "Partially verified",
    "UNVERIFIED": "Unverified",
}

DATA_NOTE = (
    "Generated from GADA shared Activity records and master data. "
    "Illustrative sample records are labelled by source system and are not "
    "verified operational intelligence. Unverified records are shown as "
    "unverified and are not confirmed data; Well is not recorded in the "
    "current data model."
)


def _iso(value: date | datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


def _unique_ordered(values: list[Any]) -> list[Any]:
    seen: set[Any] = set()
    result: list[Any] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def _month_key(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}"


def _month_label(value: date) -> str:
    return value.strftime("%b %Y")


def _month_starts(period_start: date, period_end: date) -> list[date]:
    months: list[date] = []
    cursor = date(period_start.year, period_start.month, 1)
    last = date(period_end.year, period_end.month, 1)
    guard = 0
    while cursor <= last and guard < 600:
        guard += 1
        months.append(cursor)
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)
    return months


def _role_for(activity: ActivityWindow, company_id: int) -> str:
    return "Primary" if activity.service_company_id == company_id else "Secondary"


def _rig_meta(activity: ActivityWindow) -> str:
    rig = activity.rig
    owner = rig.rig_owner.name if rig.rig_owner else None
    parts = [
        f"Owner: {owner}" if owner else None,
        f"Contractor: {rig.contractor}" if rig.contractor else None,
        f"Type: {rig.rig_type}" if rig.rig_type else None,
        f"Location: {rig.location}" if rig.location else None,
    ]
    present = [part for part in parts if part]
    return f"{' | '.join(present) if present else 'Rig metadata not recorded'} | Well: not recorded"


def _activity_row(
    activity: ActivityWindow, *, role: str | None = None
) -> dict[str, Any]:
    companies = activity.service_companies or [activity.service_company]
    primary = activity.service_company
    row = {
        "id": activity.id,
        "gad_activity_id": activity.gad_activity_id,
        "title": activity.title,
        "status": activity.status.value,
        "status_label": STATUS_LABELS[activity.status],
        "start_date": activity.start_date.isoformat(),
        "end_date": activity.end_date.isoformat(),
        "region": activity.region.name,
        "country": activity.country.name,
        "customer": activity.customer.name if activity.customer else None,
        "customer_verification": (
            VERIFICATION_LABELS.get(
                activity.customer.verification_status.value,
                activity.customer.verification_status.value,
            )
            if activity.customer
            else None
        ),
        "rig": activity.rig.name,
        "rig_id": activity.rig.id,
        "rig_active": activity.rig.is_active,
        "rig_verification": VERIFICATION_LABELS.get(
            activity.rig.verification_status.value,
            activity.rig.verification_status.value,
        ),
        "rig_owner": activity.rig.rig_owner.name if activity.rig.rig_owner else None,
        "rig_owner_verification": (
            VERIFICATION_LABELS.get(
                activity.rig.rig_owner.verification_status.value,
                activity.rig.rig_owner.verification_status.value,
            )
            if activity.rig.rig_owner
            else None
        ),
        "rig_contractor": activity.rig.contractor,
        "rig_type": activity.rig.rig_type,
        "rig_location": activity.rig.location,
        "well": "Not recorded",
        "project": activity.project.name if activity.project else None,
        "primary_company": primary.name,
        "primary_company_code": primary.code,
        "primary_company_color": primary.color,
        "primary_company_accent": primary.accent_color,
        "primary_company_verification": VERIFICATION_LABELS.get(
            primary.verification_status.value,
            primary.verification_status.value,
        ),
        "secondary_companies": [
            company.name for company in companies if company.id != primary.id
        ],
        "all_companies": [company.name for company in companies],
        "company_roles": [
            {
                "id": company.id,
                "name": company.name,
                "code": company.code,
                "role": "Primary" if company.id == primary.id else "Secondary",
            }
            for company in sorted(
                companies,
                key=lambda item: (item.id != primary.id, item.sort_order, item.name),
            )
        ],
        "service_types": [service_type.code for service_type in activity.service_types],
        "source_system": activity.source_system.name,
        "source_system_code": activity.source_system.code,
        "external_source_id": activity.external_source_id,
        "source_status": activity.source_status,
        "source_confidence": activity.source_confidence,
        "source_url": activity.source_url,
        "sync_status": activity.sync_status.value,
        "sync_status_label": SYNC_LABELS.get(
            activity.sync_status, activity.sync_status.value
        ),
        "is_manually_verified": activity.is_manually_verified,
        "last_synced_at": _iso(activity.last_synced_at),
        "field_override_count": len(activity.field_overrides),
        "notes": activity.notes,
        "role": role,
    }
    return row


def _resolve_name(db: Session, model: Any, item_id: int | None) -> str | None:
    if item_id is None:
        return None
    item = db.get(model, item_id)
    return item.name if item is not None else f"#{item_id}"


def build_report(
    db: Session,
    *,
    region_id: int | None = None,
    country_id: int | None = None,
    customer_id: int | None = None,
    rig_id: int | None = None,
    project_id: int | None = None,
    company_id: int | None = None,
    service_type_id: int | None = None,
    status: ActivityStatus | None = None,
    sync_status: SyncStatus | None = None,
    q: str | None = None,
    start: date | None = None,
    end: date | None = None,
    group_by: str = "service_company",
) -> dict[str, Any]:
    if group_by not in GROUP_BY_LABELS:
        raise ValidationError("Unknown report grouping")
    if start is not None and end is not None and end < start:
        raise ValidationError("Report end date must be on or after start date")

    activities = list_activities(
        db,
        region_id=region_id,
        country_id=country_id,
        customer_id=customer_id,
        rig_id=rig_id,
        project_id=project_id,
        company_id=company_id,
        service_type_id=service_type_id,
        status=status,
        sync_status=sync_status,
        q=q,
        start=start,
        end=end,
        limit=5000,
    )

    if start is not None:
        period_start = start
    elif activities:
        period_start = min(item.start_date for item in activities)
    else:
        period_start = date.today()
    if end is not None:
        period_end = end
    elif activities:
        period_end = max(item.end_date for item in activities)
    else:
        period_end = period_start
    if period_end < period_start:
        raise ValidationError("Report end date must be on or after start date")

    months = [
        {"key": _month_key(month), "label": _month_label(month)}
        for month in _month_starts(period_start, period_end)
    ]

    groups: list[dict[str, Any]] = []
    group_map: dict[str, dict[str, Any]] = {}

    def add_group(
        key: str,
        label: str,
        meta: str,
        color: str,
        accent: str,
        is_inactive: bool = False,
    ) -> dict[str, Any]:
        group = group_map.get(key)
        if group is None:
            group = {
                "key": key,
                "label": label,
                "meta": meta,
                "color": color,
                "accent_color": accent,
                "is_inactive": is_inactive,
                "activities": [],
                "bars": 0,
            }
            group_map[key] = group
            groups.append(group)
        return group

    if group_by == "service_company":
        ordered_companies = db.scalars(
            select(ServiceCompany)
            .options(selectinload(ServiceCompany.service_types))
            .order_by(ServiceCompany.sort_order, ServiceCompany.name)
        ).all()
        company_order = {
            company.id: index for index, company in enumerate(ordered_companies)
        }
        for activity in sorted(
            activities,
            key=lambda item: (
                item.start_date,
                item.title,
                item.id,
            ),
        ):
            linked = (
                activity.service_companies
                if activity.service_companies
                else [activity.service_company]
            )
            seen: set[int] = set()
            for company in linked:
                if company.id in seen:
                    continue
                seen.add(company.id)
                group = add_group(
                    f"company-{company.id}",
                    company.name,
                    company.code,
                    company.color,
                    company.accent_color,
                    not company.is_active,
                )
                row = _activity_row(activity, role=_role_for(activity, company.id))
                row["group_key"] = group["key"]
                row["group_label"] = group["label"]
                row["group_color"] = group["color"]
                row["group_accent"] = group["accent_color"]
                row["bar_color"] = company.color
                row["bar_accent"] = company.accent_color
                group["activities"].append(row)
                group["bars"] += 1
        groups.sort(
            key=lambda group: (
                company_order.get(int(group["key"].split("-")[1]), 10_000),
                group["label"],
            )
        )
    else:
        for activity in sorted(
            activities,
            key=lambda item: (
                item.start_date,
                item.title,
                item.id,
            ),
        ):
            if group_by == "clients":
                customer = activity.customer
                key = f"customer-{customer.id}" if customer else "customer-unassigned"
                label = customer.name if customer else "Unassigned customer"
                meta = (
                    f"{customer.code} | {activity.country.name}"
                    if customer
                    else "No customer recorded on this activity"
                )
                color = activity.service_company.color
                accent = activity.service_company.accent_color
                is_inactive = bool(customer and not customer.is_active)
            elif group_by == "rigs":
                rig = activity.rig
                key = f"rig-{rig.id}"
                label = rig.name
                meta = _rig_meta(activity)
                color = activity.service_company.color
                accent = activity.service_company.accent_color
                is_inactive = not rig.is_active
            else:
                country = activity.country
                key = f"country-{country.id}"
                label = country.name
                meta = f"Region: {activity.region.name}"
                color = activity.service_company.color
                accent = activity.service_company.accent_color
                is_inactive = False
            group = add_group(key, label, meta, color, accent, is_inactive)
            row = _activity_row(activity)
            row["group_key"] = group["key"]
            row["group_label"] = group["label"]
            row["group_color"] = group["color"]
            row["group_accent"] = group["accent_color"]
            row["bar_color"] = activity.service_company.color
            row["bar_accent"] = activity.service_company.accent_color
            group["activities"].append(row)
            group["bars"] += 1
        groups.sort(
            key=lambda group: (
                1 if group["key"] == "customer-unassigned" else 0,
                group["label"],
            )
        )

    for group in groups:
        group["activities"].sort(
            key=lambda row: (
                row["start_date"],
                row["title"],
                row["id"],
            )
        )
        group["activity_count"] = len(
            {row["id"] for row in group["activities"]}
        )

    status_counts = {
        status_value.value: 0 for status_value in ActivityStatus
    }
    sync_counts = {sync_value.value: 0 for sync_value in SyncStatus}
    company_counts: dict[str, dict[str, Any]] = {}
    for activity in activities:
        status_counts[activity.status.value] += 1
        sync_counts[activity.sync_status.value] += 1
        linked = activity.service_companies or [activity.service_company]
        for company in linked:
            entry = company_counts.setdefault(
                str(company.id),
                {
                    "id": company.id,
                    "name": company.name,
                    "code": company.code,
                    "color": company.color,
                    "accent_color": company.accent_color,
                    "is_active": company.is_active,
                    "count": 0,
                    "activity_ids": set(),
                },
            )
            entry["activity_ids"].add(activity.id)
    company_legend = []
    for entry in company_counts.values():
        entry["count"] = len(entry.pop("activity_ids"))
        company_legend.append(entry)
    company_legend.sort(key=lambda item: (-item["count"], item["name"]))

    filter_summary: list[str] = [
        f"Grouping: {GROUP_BY_LABELS[group_by]}",
        f"Period: {period_start.isoformat()} to {period_end.isoformat()}",
    ]
    optionals = [
        ("Region", _resolve_name(db, Region, region_id)),
        ("Country", _resolve_name(db, Country, country_id)),
        ("Customer", _resolve_name(db, Customer, customer_id)),
        ("Rig", _resolve_name(db, Rig, rig_id)),
        ("Project", _resolve_name(db, Project, project_id)),
        ("Company", _resolve_name(db, ServiceCompany, company_id)),
        ("Service type", _resolve_name(db, ServiceType, service_type_id)),
        ("Status", STATUS_LABELS[status.value] if status else None),
        ("Sync status", SYNC_LABELS[sync_status] if sync_status else None),
        ("Search", f'"{q.strip()}"' if q and q.strip() else None),
    ]
    for label, value in optionals:
        if value:
            filter_summary.append(f"{label}: {value}")

    return {
        "report_type": "GADA Activity Plan",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "report_date": datetime.now(timezone.utc).date().isoformat(),
        "group_by": group_by,
        "group_by_label": GROUP_BY_LABELS[group_by],
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "months": months,
        "filter_summary": filter_summary,
        "totals": {
            "activity_count": len(activities),
            "bar_count": sum(group["bars"] for group in groups),
            "group_count": len(groups),
            "status_counts": status_counts,
            "sync_counts": sync_counts,
            "status_labels": {
                key.value: label for key, label in STATUS_LABELS.items()
            },
            "sync_labels": {
                key.value: label for key, label in SYNC_LABELS.items()
            },
        },
        "company_legend": company_legend,
        "groups": groups,
        "activities": [
            _activity_row(activity)
            for activity in sorted(
                activities,
                key=lambda item: (
                    item.start_date,
                    item.title,
                    item.id,
                ),
            )
        ],
        "data_note": DATA_NOTE,
    }


# ---------------------------------------------------------------------------
# PDF (A3 landscape)
# ---------------------------------------------------------------------------


def _hex_color(value: str | None, fallback: str = "#475569"):
    try:
        return HexColor(value or fallback)
    except Exception:  # pragma: no cover - defensive colour parsing
        return HexColor(fallback)


def _fit_text(
    text: str, max_width: float, font_name: str = "Helvetica", size: float = 8
) -> str:
    text = (text or "").replace("\n", " ").strip()
    if stringWidth(text, font_name, size) <= max_width:
        return text
    trimmed = text
    while trimmed and stringWidth(trimmed + "...", font_name, size) > max_width:
        trimmed = trimmed[:-1]
    return (trimmed + "...") if trimmed else ""


def _pdf_bytes(dataset: dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    page_width, page_height = landscape(A3)
    page_w, page_h = page_width, page_height
    margin = 26.0
    c = canvas.Canvas(
        buffer,
        pagesize=(page_w, page_h),
        pageCompression=0,
    )
    c.setTitle(
        f"GADA Activity Plan - {dataset['group_by_label']} - {dataset['report_date']}"
    )
    c.setAuthor("GADA - Global Aurvin Drilling Activity")
    c.setSubject("Activity window plan and structured report")
    footer_y = margin + 4
    page_number = 0

    def footer() -> None:
        nonlocal page_number
        page_number += 1
        c.setFont("Helvetica", 7)
        c.setFillColor(HexColor("#64748b"))
        c.drawString(
            margin,
            footer_y,
            _fit_text(
                f"GADA Activity Plan | {dataset['group_by_label']} | "
                f"Report date {dataset['report_date']} | "
                f"{dataset['totals']['activity_count']} unique activities | "
                "Source and verification status shown per record; unverified data is not confirmed.",
                page_w - 2 * margin - 70,
                size=7,
            ),
        )
        c.drawRightString(
            page_w - margin, footer_y, f"Page {page_number}"
        )

    def draw_header(compact: bool = False) -> float:
        top = page_h - margin
        c.setFillColor(HexColor("#0f172a"))
        c.setFont("Helvetica-Bold", 17 if not compact else 13)
        c.drawString(margin, top - 16, "GADA Activity Plan Report")
        c.setFont("Helvetica", 8.5)
        c.setFillColor(HexColor("#334155"))
        c.drawString(
            margin,
            top - 30,
            _fit_text(" | ".join(dataset["filter_summary"]), page_w - 2 * margin - 170, size=8.5),
        )
        c.setFillColor(HexColor("#64748b"))
        c.setFont("Helvetica", 8)
        totals = dataset["totals"]
        summary = (
            f"Report date: {dataset['report_date']}  |  "
            f"Period: {dataset['period_start']} to {dataset['period_end']}  |  "
            f"Unique activities: {totals['activity_count']}  |  "
            f"Bars in view: {totals['bar_count']}  |  "
            f"Groups: {totals['group_count']}"
        )
        c.drawString(margin, top - 43, _fit_text(summary, page_w - 2 * margin, size=8))
        status_bits = [
            f"{label}: {totals['status_counts'].get(key, 0)}"
            for key, label in totals["status_labels"].items()
        ]
        c.drawString(
            margin,
            top - 56,
            _fit_text("Status totals - " + ", ".join(status_bits), page_w - 2 * margin, size=7.5),
        )
        if compact:
            return top - 68

        # Company legend swatches with wrapped layout.
        legend_y = top - 74
        cursor_x = margin
        c.setFont("Helvetica", 7.5)
        for entry in dataset["company_legend"]:
            label = f"{entry['name']} ({entry['count']})"
            item_w = stringWidth(label, "Helvetica", 7.5) + 26
            if cursor_x + item_w > page_w - margin:
                cursor_x = margin
                legend_y -= 13
            swatch = _hex_color(entry.get("color"), "#475569")
            accent = _hex_color(entry.get("accent_color"), "#ffffff")
            c.setFillColor(swatch)
            c.roundRect(cursor_x, legend_y - 1, 12, 8, 2, fill=1, stroke=0)
            c.setStrokeColor(accent)
            c.setLineWidth(0.9)
            c.roundRect(cursor_x + 1, legend_y, 10, 6, 1.5, fill=0, stroke=1)
            c.setFillColor(HexColor("#334155"))
            c.setFont("Helvetica", 7.5)
            c.drawString(cursor_x + 16, legend_y, label)
            cursor_x += item_w
        legend_y -= 17
        c.setFont("Helvetica-Oblique", 7)
        c.setFillColor(HexColor("#64748b"))
        c.drawString(
            margin,
            legend_y,
            _fit_text("Note: " + dataset["data_note"], page_w - 2 * margin, size=7),
        )
        return legend_y - 12

    label_w = 226.0
    timeline_x = margin + label_w
    timeline_w = page_w - 2 * margin - label_w
    months = dataset["months"]
    month_count = max(len(months), 1)
    month_w = timeline_w / month_count
    period_start = date.fromisoformat(dataset["period_start"])
    period_end = date.fromisoformat(dataset["period_end"])
    total_days = max((period_end - period_start).days + 1, 1)

    def draw_table_header(y_top: float) -> float:
        row_h = 34.0
        y = y_top - row_h
        c.setFillColor(HexColor("#f1f5f9"))
        c.rect(margin, y, page_w - 2 * margin, row_h, fill=1, stroke=0)
        c.setStrokeColor(HexColor("#cbd5e1"))
        c.setLineWidth(0.5)
        c.rect(margin, y, page_w - 2 * margin, row_h, fill=0, stroke=1)
        c.setFillColor(HexColor("#0f172a"))
        c.setFont("Helvetica-Bold", 8)
        c.drawString(margin + 6, y + row_h / 2 - 3, "Group / Activity window")
        for index, month in enumerate(months):
            x = timeline_x + index * month_w
            c.setStrokeColor(HexColor("#e2e8f0"))
            c.line(x, y, x, y_top)
            c.setFillColor(HexColor("#334155"))
            c.setFont("Helvetica-Bold", 7.5)
            c.drawCentredString(
                x + month_w / 2,
                y + row_h / 2 - 3,
                _fit_text(month["label"], month_w - 4, "Helvetica-Bold", 7.5),
            )
        c.line(margin + label_w, y, margin + label_w, y_top)
        return y

    def draw_bar_row(row: dict[str, Any], y: float, row_h: float, role: str | None) -> None:
        c.setStrokeColor(HexColor("#e2e8f0"))
        c.setLineWidth(0.4)
        c.line(margin, y, page_w - margin, y)
        c.setFillColor(HexColor("#0f172a"))
        c.setFont("Helvetica", 7.5)
        title = _fit_text(row["title"], label_w - 12, size=7.5)
        c.drawString(margin + 5, y + row_h - 9, title)
        sub_parts = [row["gad_activity_id"], row["status_label"]]
        if role:
            sub_parts.append(role)
        if row.get("source_system"):
            sub_parts.append(row["source_system"])
        if row.get("is_manually_verified"):
            sub_parts.append("locally verified")
        c.setFont("Helvetica", 6.3)
        c.setFillColor(HexColor("#64748b"))
        c.drawString(
            margin + 5,
            y + 5,
            _fit_text(" | ".join(sub_parts), label_w - 12, size=6.3),
        )
        start = date.fromisoformat(row["start_date"])
        end = date.fromisoformat(row["end_date"])
        clipped_start = max(start, period_start)
        clipped_end = min(end, period_end)
        if clipped_end < clipped_start:
            return
        x0 = timeline_x + ((clipped_start - period_start).days / total_days) * timeline_w
        x1 = timeline_x + (((clipped_end - period_start).days + 1) / total_days) * timeline_w
        bar_w = max(x1 - x0, 3.0)
        bar_h = 12.0
        bar_y = y + (row_h - bar_h) / 2 + 1.5
        color = _hex_color(
            row.get("bar_color")
            or row.get("group_color")
            or row.get("primary_company_color"),
            "#475569",
        )
        accent = _hex_color(
            row.get("bar_accent")
            or row.get("group_accent")
            or row.get("primary_company_accent"),
            "#ffffff",
        )
        c.setFillColor(color)
        c.roundRect(x0, bar_y, bar_w, bar_h, 2.5, fill=1, stroke=0)
        c.setStrokeColor(accent)
        c.setLineWidth(0.8)
        c.line(x0 + 1, bar_y + 1, x0 + 1, bar_y + bar_h - 1)
        codes = ", ".join(row.get("service_types") or [])
        if bar_w > 26 and codes:
            c.setFillColor(white)
            c.setFont("Helvetica-Bold", 6)
            c.drawString(
                x0 + 4, bar_y + 4, _fit_text(codes, bar_w - 7, "Helvetica-Bold", 6)
            )

    # --- Timeline pages -------------------------------------------------
    y = draw_header(compact=False)
    y = draw_table_header(y)
    row_h = 23.0
    group_h = 27.0
    bottom_limit = footer_y + 16

    for group in dataset["groups"]:
        if y - group_h < bottom_limit:
            footer()
            c.showPage()
            y = draw_header(compact=True)
            y = draw_table_header(y)
        c.setFillColor(
            _hex_color(
                _blend_hex(group.get("color") or "#64748b", "#ffffff", 0.86)
            )
        )
        c.rect(margin, y - group_h, page_w - 2 * margin, group_h, fill=1, stroke=0)
        c.setFillColor(_hex_color(group.get("color"), "#475569"))
        c.circle(margin + 9, y - group_h / 2, 3.2, fill=1, stroke=0)
        c.setFillColor(HexColor("#0f172a"))
        c.setFont("Helvetica-Bold", 8.4)
        c.drawString(
            margin + 17,
            y - 10.5,
            _fit_text(group["label"], label_w - 70, "Helvetica-Bold", 8.4),
        )
        c.setFont("Helvetica", 6.4)
        c.setFillColor(HexColor("#475569"))
        c.drawString(
            margin + 17,
            y - 21,
            _fit_text(group.get("meta") or "", label_w - 70, size=6.4),
        )
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(HexColor("#475569"))
        c.drawRightString(
            margin + label_w - 5,
            y - group_h / 2 - 2.5,
            f"{group['bars']} bar{'s' if group['bars'] != 1 else ''}",
        )
        y -= group_h
        for row in group["activities"]:
            if y - row_h < bottom_limit:
                footer()
                c.showPage()
                y = draw_header(compact=True)
                y = draw_table_header(y)
            draw_bar_row(row, y - row_h, row_h, row.get("role"))
            y -= row_h

    if not dataset["groups"]:
        c.setFillColor(HexColor("#64748b"))
        c.setFont("Helvetica", 10)
        c.drawString(margin + 8, y - 24, "No activity windows match this report scope.")

    # --- Detail table pages --------------------------------------------
    footer()
    c.showPage()
    detail_columns = [
        ("GAD ID", 56),
        ("Activity", 112),
        ("Group", 72),
        ("Role", 36),
        ("Start", 47),
        ("End", 47),
        ("Status", 42),
        ("Customer", 62),
        ("Rig", 60),
        ("Primary company", 56),
        ("Secondary companies", 60),
        ("Source", 54),
        ("Sync / verified", 120),
        ("Notes", 0),
    ]
    fixed_width = sum(width for _, width in detail_columns if width)
    detail_columns[-1] = ("Notes", page_w - 2 * margin - fixed_width)
    y = draw_header(compact=True)
    c.setFillColor(HexColor("#0f172a"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin, y - 4, "Activity detail register (one row per grouped bar)")
    y -= 14

    def draw_detail_header(y_pos: float) -> float:
        y_row = y_pos - 19
        c.setFillColor(HexColor("#1e293b"))
        c.rect(margin, y_row, page_w - 2 * margin, 19, fill=1, stroke=0)
        x = margin
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 6.8)
        for label, width in detail_columns:
            c.drawString(x + 3, y_row + 6, label)
            x += width
        return y_row

    y = draw_detail_header(y)
    detail_row_h = 18.0
    detail_bottom = footer_y + 14
    detail_rows = [
        (group, row)
        for group in dataset["groups"]
        for row in group["activities"]
    ]
    for group, row in detail_rows:
        if y - detail_row_h < detail_bottom:
            footer()
            c.showPage()
            y = draw_header(compact=True)
            c.setFillColor(HexColor("#0f172a"))
            c.setFont("Helvetica-Bold", 10)
            c.drawString(margin, y - 4, "Activity detail register (continued)")
            y = draw_detail_header(y - 14)
        y -= detail_row_h
        c.setStrokeColor(HexColor("#e2e8f0"))
        c.setLineWidth(0.3)
        c.line(margin, y, page_w - margin, y)
        values = [
            row["gad_activity_id"],
            row["title"],
            group["label"],
            row.get("role") or "",
            row["start_date"],
            row["end_date"],
            row["status_label"],
            row.get("customer") or "Unassigned",
            row["rig"],
            row["primary_company"],
            ", ".join(row.get("secondary_companies") or []) or "-",
            row["source_system"],
            f"{row['sync_status_label']} / "
            f"{'Locally verified' if row['is_manually_verified'] else 'Not manually verified'}",
            row.get("notes") or "",
        ]
        x = margin
        c.setFont("Helvetica", 6.3)
        c.setFillColor(HexColor("#1f2937"))
        for (label, width), value in zip(detail_columns, values, strict=True):
            c.drawString(x + 3, y + 5, _fit_text(str(value), width - 6, size=6.3))
            x += width
    if not detail_rows:
        c.setFillColor(HexColor("#64748b"))
        c.setFont("Helvetica", 8)
        c.drawString(margin + 4, y - 16, "No activity records in this report scope.")

    footer()
    c.showPage()
    c.save()
    return buffer.getvalue()


def _blend_hex(foreground: str, background: str, amount: float) -> str:
    def parse(value: str) -> tuple[int, int, int]:
        clean = (value or "").replace("#", "")
        if len(clean) != 6:
            return (100, 116, 139)
        try:
            return (
                int(clean[0:2], 16),
                int(clean[2:4], 16),
                int(clean[4:6], 16),
            )
        except ValueError:
            return (100, 116, 139)

    fg = parse(foreground)
    bg = parse(background)
    mixed = tuple(
        int(round(bg[index] * amount + fg[index] * (1 - amount)))
        for index in range(3)
    )
    return "#{:02x}{:02x}{:02x}".format(*mixed)


# ---------------------------------------------------------------------------
# XLSX (structured workbook)
# ---------------------------------------------------------------------------


def _excel_date(value: str | None) -> date | str | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return value


def _xlsx_bytes(dataset: dict[str, Any]) -> bytes:
    workbook = Workbook()
    header_fill = PatternFill("solid", start_color="1E293B", end_color="1E293B")
    header_font = Font(bold=True, color="FFFFFF", size=10)
    section_fill = PatternFill("solid", start_color="E2E8F0", end_color="E2E8F0")
    thin = Side(style="thin", color="E2E8F0")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")

    def style_header(ws, row_index: int, columns: int) -> None:
        for column in range(1, columns + 1):
            cell = ws.cell(row=row_index, column=column)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(
                wrap_text=True, vertical="center", horizontal="center"
            )
            cell.border = border

    # --- Summary --------------------------------------------------------
    summary = workbook.active
    summary.title = "Summary"
    summary["A1"] = "GADA Activity Plan Report"
    summary["A1"].font = Font(bold=True, size=16, color="0F172A")
    summary["A2"] = "Generated from shared GADA Activity records"
    summary["A2"].font = Font(italic=True, size=10, color="475569")
    summary_rows: list[tuple[str, Any]] = [
        ("Report date", _excel_date(dataset["report_date"])),
        ("Generated at (UTC)", dataset["generated_at"]),
        ("Grouping", dataset["group_by_label"]),
        ("Period start", _excel_date(dataset["period_start"])),
        ("Period end", _excel_date(dataset["period_end"])),
        ("Unique activity windows", dataset["totals"]["activity_count"]),
        ("Grouped bars in view", dataset["totals"]["bar_count"]),
        ("Groups", dataset["totals"]["group_count"]),
        ("Data note", dataset["data_note"]),
    ]
    for label in dataset["filter_summary"]:
        summary_rows.append(("Report filter", label))
    row_index = 4
    for label, value in summary_rows:
        summary.cell(row=row_index, column=1, value=label).font = Font(
            bold=True, color="334155", size=9
        )
        cell = summary.cell(row=row_index, column=2, value=value)
        cell.alignment = wrap
        if isinstance(value, date):
            cell.number_format = "yyyy-mm-dd"
        row_index += 1

    row_index += 1
    summary.cell(row=row_index, column=1, value="Company roles legend").font = Font(
        bold=True, size=11, color="0F172A"
    )
    row_index += 1
    summary.cell(row=row_index, column=1, value="Company")
    summary.cell(row=row_index, column=2, value="Code")
    summary.cell(row=row_index, column=3, value="Linked activities")
    summary.cell(row=row_index, column=4, value="Active")
    summary.cell(row=row_index, column=5, value="Colour")
    style_header(summary, row_index, 5)
    for entry in dataset["company_legend"]:
        row_index += 1
        summary.cell(row=row_index, column=1, value=entry["name"])
        summary.cell(row=row_index, column=2, value=entry["code"])
        summary.cell(row=row_index, column=3, value=entry["count"])
        summary.cell(row=row_index, column=4, value="Yes" if entry["is_active"] else "No")
        color_cell = summary.cell(row=row_index, column=5, value=entry["color"])
        try:
            color_cell.fill = PatternFill(
                "solid",
                start_color=entry["color"].replace("#", ""),
                end_color=entry["color"].replace("#", ""),
            )
            color_cell.font = Font(color="FFFFFF", bold=True)
        except Exception:
            pass

    row_index += 2
    summary.cell(row=row_index, column=1, value="Status totals").font = Font(
        bold=True, size=11, color="0F172A"
    )
    row_index += 1
    summary.cell(row=row_index, column=1, value="Status")
    summary.cell(row=row_index, column=2, value="Unique activities")
    style_header(summary, row_index, 2)
    for key, label in dataset["totals"]["status_labels"].items():
        row_index += 1
        summary.cell(row=row_index, column=1, value=label)
        summary.cell(row=row_index, column=2, value=dataset["totals"]["status_counts"].get(key, 0))

    row_index += 2
    summary.cell(row=row_index, column=1, value="Source / sync totals").font = Font(
        bold=True, size=11, color="0F172A"
    )
    row_index += 1
    summary.cell(row=row_index, column=1, value="Sync status")
    summary.cell(row=row_index, column=2, value="Unique activities")
    style_header(summary, row_index, 2)
    for key, label in dataset["totals"]["sync_labels"].items():
        row_index += 1
        summary.cell(row=row_index, column=1, value=label)
        summary.cell(row=row_index, column=2, value=dataset["totals"]["sync_counts"].get(key, 0))

    summary.column_dimensions["A"].width = 28
    summary.column_dimensions["B"].width = 64
    summary.column_dimensions["C"].width = 18
    summary.column_dimensions["D"].width = 12
    summary.column_dimensions["E"].width = 14

    # --- Gantt Data (grouped bars) -------------------------------------
    gantt_sheet = workbook.create_sheet("Gantt Data")
    gantt_columns = [
        "Group key",
        "Group label",
        "Group metadata",
        "Role",
        "GAD Activity ID",
        "Title",
        "Start date",
        "End date",
        "GADA status",
        "Customer",
        "Rig",
        "Rig owner",
        "Rig contractor",
        "Rig type",
        "Rig location",
        "Well",
        "Project",
        "Country",
        "Region",
        "Primary company",
        "Secondary companies",
        "All companies",
        "Service types",
        "Source system",
        "External source ID",
        "Source status",
        "Source confidence",
        "Source URL",
        "Sync status",
        "Locally verified",
        "Last synced",
        "Customer verification",
        "Rig verification",
        "Rig owner verification",
        "Primary company verification",
        "Overrides recorded",
        "Notes",
    ]
    gantt_sheet.append(gantt_columns)
    style_header(gantt_sheet, 1, len(gantt_columns))
    for group in dataset["groups"]:
        for row in group["activities"]:
            gantt_sheet.append(
                [
                    group["key"],
                    group["label"],
                    group.get("meta") or "",
                    row.get("role") or "",
                    row["gad_activity_id"],
                    row["title"],
                    _excel_date(row["start_date"]),
                    _excel_date(row["end_date"]),
                    row["status_label"],
                    row.get("customer") or "Unassigned",
                    row["rig"],
                    row.get("rig_owner") or "",
                    row.get("rig_contractor") or "",
                    row.get("rig_type") or "",
                    row.get("rig_location") or "",
                    row.get("well") or "Not recorded",
                    row.get("project") or "",
                    row["country"],
                    row["region"],
                    row["primary_company"],
                    ", ".join(row.get("secondary_companies") or []),
                    ", ".join(row.get("all_companies") or []),
                    ", ".join(row.get("service_types") or []),
                    row["source_system"],
                    row.get("external_source_id") or "",
                    row.get("source_status") or "",
                    row.get("source_confidence"),
                    row.get("source_url") or "",
                    row["sync_status_label"],
                    "Yes" if row["is_manually_verified"] else "No",
                    _excel_date(row.get("last_synced_at")),
                    row.get("customer_verification") or "",
                    row.get("rig_verification") or "",
                    row.get("rig_owner_verification") or "",
                    row.get("primary_company_verification") or "",
                    row.get("field_override_count", 0),
                    row.get("notes") or "",
                ]
            )
    gantt_sheet.freeze_panes = "F2"
    gantt_sheet.auto_filter.ref = gantt_sheet.dimensions
    for index, width in enumerate(
        [
            14,
            22,
            44,
            10,
            16,
            42,
            12,
            12,
            12,
            22,
            24,
            22,
            20,
            16,
            22,
            14,
            26,
            16,
            14,
            20,
            26,
            30,
            14,
            18,
            18,
            18,
            12,
            32,
            18,
            13,
            18,
            16,
            14,
            16,
            18,
            12,
            42,
        ],
        start=1,
    ):
        gantt_sheet.column_dimensions[get_column_letter(index)].width = width
    for row in gantt_sheet.iter_rows(min_row=2):
        for cell in row:
            cell.border = border
            cell.alignment = Alignment(vertical="top")
            if cell.column in (7, 8, 31) and isinstance(cell.value, date):
                cell.number_format = "yyyy-mm-dd"

    # --- Activities (unique record register) ---------------------------
    activities_sheet = workbook.create_sheet("Activities")
    activity_columns = [
        "GAD Activity ID",
        "Internal ID",
        "Title",
        "Status",
        "Start date",
        "End date",
        "Region",
        "Country",
        "Customer",
        "Customer verification",
        "Rig",
        "Rig owner",
        "Rig contractor",
        "Rig type",
        "Rig location",
        "Well",
        "Rig verification",
        "Rig owner verification",
        "Project",
        "Primary company",
        "Primary company code",
        "Primary company verification",
        "Secondary companies",
        "All companies (roles)",
        "Service types",
        "Source system",
        "External source ID",
        "Source status",
        "Source confidence",
        "Source URL",
        "Sync status",
        "Locally verified",
        "Last synced",
        "Overrides recorded",
        "Notes",
    ]
    activities_sheet.append(activity_columns)
    style_header(activities_sheet, 1, len(activity_columns))
    for row in dataset["activities"]:
        roles = "; ".join(
            f"{item['name']} ({item['role']})"
            for item in row.get("company_roles", [])
        )
        activities_sheet.append(
            [
                row["gad_activity_id"],
                row["id"],
                row["title"],
                row["status_label"],
                _excel_date(row["start_date"]),
                _excel_date(row["end_date"]),
                row["region"],
                row["country"],
                row.get("customer") or "Unassigned",
                row.get("customer_verification") or "",
                row["rig"],
                row.get("rig_owner") or "",
                row.get("rig_contractor") or "",
                row.get("rig_type") or "",
                row.get("rig_location") or "",
                row.get("well") or "Not recorded",
                row.get("rig_verification") or "",
                row.get("rig_owner_verification") or "",
                row.get("project") or "",
                row["primary_company"],
                row["primary_company_code"],
                row.get("primary_company_verification") or "",
                ", ".join(row.get("secondary_companies") or []),
                roles,
                ", ".join(row.get("service_types") or []),
                row["source_system"],
                row.get("external_source_id") or "",
                row.get("source_status") or "",
                row.get("source_confidence"),
                row.get("source_url") or "",
                row["sync_status_label"],
                "Yes" if row["is_manually_verified"] else "No",
                _excel_date(row.get("last_synced_at")),
                row.get("field_override_count", 0),
                row.get("notes") or "",
            ]
        )
    activities_sheet.freeze_panes = "D2"
    activities_sheet.auto_filter.ref = activities_sheet.dimensions
    for index, width in enumerate(
        [
            16,
            10,
            42,
            12,
            12,
            12,
            14,
            16,
            22,
            18,
            24,
            22,
            20,
            16,
            22,
            14,
            16,
            16,
            26,
            20,
            14,
            18,
            26,
            48,
            14,
            18,
            18,
            18,
            12,
            32,
            18,
            13,
            18,
            12,
            42,
        ],
        start=1,
    ):
        activities_sheet.column_dimensions[get_column_letter(index)].width = width
    for row in activities_sheet.iter_rows(min_row=2):
        for cell in row:
            cell.border = border
            cell.alignment = Alignment(vertical="top")
            if cell.column in (5, 6, 33) and isinstance(cell.value, date):
                cell.number_format = "yyyy-mm-dd"

    # --- Timeline (monthly grid) ---------------------------------------
    timeline_sheet = workbook.create_sheet("Monthly Timeline")
    months = dataset["months"]
    timeline_sheet.append(
        [
            "Group",
            "Role",
            "GAD Activity ID",
            "Activity",
            "Start date",
            "End date",
        ]
        + [month["label"] for month in months]
    )
    style_header(timeline_sheet, 1, 6 + len(months))
    month_bounds = []
    for month in months:
        year, month_number = (int(part) for part in month["key"].split("-"))
        month_start = date(year, month_number, 1)
        if month_number == 12:
            month_end = date(year + 1, 1, 1)
        else:
            month_end = date(year, month_number + 1, 1)
        month_bounds.append((month_start, month_end))
    for group in dataset["groups"]:
        for row in group["activities"]:
            start = date.fromisoformat(row["start_date"])
            end = date.fromisoformat(row["end_date"])
            marks = []
            for month_start, next_month in month_bounds:
                month_end = date.fromordinal(next_month.toordinal() - 1)
                marks.append("Yes" if start <= month_end and end >= month_start else "")
            timeline_sheet.append(
                [
                    group["label"],
                    row.get("role") or "",
                    row["gad_activity_id"],
                    row["title"],
                    _excel_date(row["start_date"]),
                    _excel_date(row["end_date"]),
                    *marks,
                ]
            )
            excel_row = timeline_sheet.max_row
            for offset, mark in enumerate(marks):
                if not mark:
                    continue
                cell = timeline_sheet.cell(row=excel_row, column=7 + offset)
                try:
                    cell.fill = PatternFill(
                        "solid",
                        start_color=(row.get("bar_color") or group.get("color") or "#475569").replace("#", ""),
                        end_color=(row.get("bar_color") or group.get("color") or "#475569").replace("#", ""),
                    )
                    cell.font = Font(color="FFFFFF", size=8, bold=True)
                except Exception:
                    pass
                cell.alignment = Alignment(horizontal="center")
    timeline_sheet.freeze_panes = "G2"
    timeline_sheet.column_dimensions["A"].width = 24
    timeline_sheet.column_dimensions["B"].width = 10
    timeline_sheet.column_dimensions["C"].width = 16
    timeline_sheet.column_dimensions["D"].width = 42
    timeline_sheet.column_dimensions["E"].width = 12
    timeline_sheet.column_dimensions["F"].width = 12
    for index in range(7, 7 + len(months)):
        timeline_sheet.column_dimensions[get_column_letter(index)].width = 13

    for sheet in workbook.worksheets:
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.paperSize = sheet.PAPERSIZE_A3
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0

    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def render_report_pdf(dataset: dict[str, Any]) -> bytes:
    return _pdf_bytes(dataset)


def render_report_xlsx(dataset: dict[str, Any]) -> bytes:
    return _xlsx_bytes(dataset)
