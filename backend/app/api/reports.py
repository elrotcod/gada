"""Activity report dataset and PDF/XLSX export API."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import ActivityStatus, SyncStatus
from app.schemas import ActivityReportRead
from app.services import reports as report_service

router = APIRouter(prefix="/reports", tags=["reports"])

GroupBy = Literal["service_company", "clients", "rigs", "country"]


def _build(
    db: Session,
    *,
    region_id: int | None,
    country_id: int | None,
    customer_id: int | None,
    rig_id: int | None,
    project_id: int | None,
    company_id: int | None,
    service_type_id: int | None,
    status_filter: ActivityStatus | None,
    sync_status: SyncStatus | None,
    q: str | None,
    start: date | None,
    end: date | None,
    group_by: GroupBy,
) -> dict:
    return report_service.build_report(
        db,
        region_id=region_id,
        country_id=country_id,
        customer_id=customer_id,
        rig_id=rig_id,
        project_id=project_id,
        company_id=company_id,
        service_type_id=service_type_id,
        status=status_filter,
        sync_status=sync_status,
        q=q,
        start=start,
        end=end,
        group_by=group_by,
    )


@router.get("/activities", response_model=ActivityReportRead)
def activity_report(
    region_id: int | None = None,
    country_id: int | None = None,
    customer_id: int | None = None,
    rig_id: int | None = None,
    project_id: int | None = None,
    company_id: int | None = None,
    service_type_id: int | None = None,
    status_filter: ActivityStatus | None = Query(default=None, alias="status"),
    sync_status: SyncStatus | None = None,
    q: str | None = Query(default=None, max_length=200),
    start: date | None = None,
    end: date | None = None,
    group_by: GroupBy = "service_company",
    db: Session = Depends(get_db),
):
    return _build(
        db,
        region_id=region_id,
        country_id=country_id,
        customer_id=customer_id,
        rig_id=rig_id,
        project_id=project_id,
        company_id=company_id,
        service_type_id=service_type_id,
        status_filter=status_filter,
        sync_status=sync_status,
        q=q,
        start=start,
        end=end,
        group_by=group_by,
    )


@router.get("/activities/export")
def export_activity_report(
    export_format: Literal["pdf", "xlsx"] = Query(default="pdf", alias="format"),
    region_id: int | None = None,
    country_id: int | None = None,
    customer_id: int | None = None,
    rig_id: int | None = None,
    project_id: int | None = None,
    company_id: int | None = None,
    service_type_id: int | None = None,
    status_filter: ActivityStatus | None = Query(default=None, alias="status"),
    sync_status: SyncStatus | None = None,
    q: str | None = Query(default=None, max_length=200),
    start: date | None = None,
    end: date | None = None,
    group_by: GroupBy = "service_company",
    db: Session = Depends(get_db),
) -> Response:
    dataset = _build(
        db,
        region_id=region_id,
        country_id=country_id,
        customer_id=customer_id,
        rig_id=rig_id,
        project_id=project_id,
        company_id=company_id,
        service_type_id=service_type_id,
        status_filter=status_filter,
        sync_status=sync_status,
        q=q,
        start=start,
        end=end,
        group_by=group_by,
    )
    if export_format == "pdf":
        content = report_service.render_report_pdf(dataset)
        media_type = "application/pdf"
        extension = "pdf"
    else:
        content = report_service.render_report_xlsx(dataset)
        media_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        extension = "xlsx"
    filename = (
        f"GADA-Activity-Plan-{dataset['report_date']}-"
        f"{group_by}-{dataset['period_start']}-to-{dataset['period_end']}."
        f"{extension}"
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
