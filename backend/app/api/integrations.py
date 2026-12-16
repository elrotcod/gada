"""Integration queue API (prepared for ADI, no outbound calls in Phase 1)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_integration_key
from app.database import get_db
from app.enums import QueueStatus
from app.schemas import IncomingActivityCreate, IncomingActivityRead, SourceSystemRead
from app.services import integration as service

router = APIRouter(
    prefix="/integrations",
    tags=["integrations"],
    dependencies=[Depends(require_integration_key)],
)


@router.get("/sources", response_model=list[SourceSystemRead])
def list_sources(db: Session = Depends(get_db)):
    return service.list_sources(db)


@router.get("/incoming", response_model=list[IncomingActivityRead])
def list_incoming(
    queue_status: QueueStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    return service.list_incoming(db, status=queue_status, limit=limit)


@router.post(
    "/incoming",
    response_model=IncomingActivityRead,
    status_code=status.HTTP_201_CREATED,
)
def enqueue_incoming(
    payload: IncomingActivityCreate,
    db: Session = Depends(get_db),
):
    """Accept an ADI/external change candidate.

    The response marks duplicate_detected when Source System + External Source ID
    already maps to a GADA activity. That activity is the update target; a second
    GADA activity is never created for the same key.
    """
    return service.create_incoming(db, payload)
