"""Health endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import __version__
from app.config import settings
from app.database import get_db

router = APIRouter(tags=["system"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    database = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # pragma: no cover - only hit when DB is down
        database = "unavailable"

    payload = {
        "status": "ok" if database == "ok" else "degraded",
        "database": database,
        "version": __version__,
        "environment": settings.environment,
        "time": datetime.now(timezone.utc).isoformat(),
    }
    if database != "ok":
        return JSONResponse(status_code=503, content=payload)
    return payload
