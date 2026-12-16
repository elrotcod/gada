"""Activities API."""

from datetime import date

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.enums import ActivityStatus, SyncStatus
from app.schemas import ActivityCreate, ActivityRead, ActivityUpdate, OverrideRead
from app.services import activities as service

router = APIRouter(prefix="/activities", tags=["activities"])


@router.get("", response_model=list[ActivityRead])
def list_activities(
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
    limit: int = Query(default=2000, ge=1, le=5000),
    db: Session = Depends(get_db),
):
    return service.list_activities(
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
        limit=limit,
    )


@router.get("/{activity_id}", response_model=ActivityRead)
def get_activity(activity_id: int, db: Session = Depends(get_db)):
    return service.get_activity(db, activity_id)


@router.post("", response_model=ActivityRead, status_code=status.HTTP_201_CREATED)
def create_activity(payload: ActivityCreate, db: Session = Depends(get_db)):
    return service.create_activity(db, payload)


@router.patch("/{activity_id}", response_model=ActivityRead)
def update_activity(
    activity_id: int,
    payload: ActivityUpdate,
    db: Session = Depends(get_db),
):
    return service.update_activity(db, activity_id, payload)


@router.put("/{activity_id}", response_model=ActivityRead)
def replace_activity(
    activity_id: int,
    payload: ActivityUpdate,
    db: Session = Depends(get_db),
):
    return service.update_activity(db, activity_id, payload)


@router.delete("/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_activity(activity_id: int, db: Session = Depends(get_db)) -> Response:
    service.delete_activity(db, activity_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{activity_id}/overrides", response_model=list[OverrideRead])
def list_overrides(activity_id: int, db: Session = Depends(get_db)):
    return service.list_overrides(db, activity_id)
