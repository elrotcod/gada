"""FastAPI entrypoint for Global Aurvin Drilling Activity (GADA)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app import __version__
from app.api.router import api_router
from app.config import settings
from app.database import SessionLocal
from app.services.errors import ServiceError
from app.services.seed import seed_if_empty, seed_master_data

logger = logging.getLogger("gad")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.auto_seed:
        db = SessionLocal()
        try:
            seeded = seed_if_empty(db)
            master_changed = seed_master_data(db)
            if seeded or master_changed:
                logger.info(
                    "GADA reference, master and Australia sample data ready"
                )
        except Exception:  # pragma: no cover - depends on local DB state
            logger.exception(
                "Seed skipped. Has 'alembic upgrade head' been run and is "
                "PostgreSQL reachable?"
            )
        finally:
            db.close()
    yield


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "Operational drilling activity planning and competitive-intelligence "
            "foundation. GADA is an independent multi-user web application; it "
            "does not modify or depend on ADI source code."
        ),
        lifespan=lifespan,
        openapi_tags=[
            {"name": "system", "description": "Health and readiness"},
            {"name": "reference", "description": "Hierarchy, bootstrap and company directory"},
            {"name": "activities", "description": "Activity window CRUD"},
            {"name": "integrations", "description": "Prepared ADI/external ingestion queue"},
        ],
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    @application.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=()"
        return response

    @application.exception_handler(ServiceError)
    async def service_error_handler(_: Request, exc: ServiceError):
        content = {"detail": exc.detail}
        content.update(exc.extra)
        return JSONResponse(status_code=exc.status_code, content=content)

    @application.exception_handler(IntegrityError)
    async def integrity_error_handler(_: Request, exc: IntegrityError):
        logger.warning("Database integrity error: %s", exc)
        return JSONResponse(
            status_code=409,
            content={
                "detail": (
                    "The change conflicts with existing data. "
                    "Check duplicate source keys or referenced records."
                )
            },
        )

    @application.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "name": "Global Aurvin Drilling Activity",
            "version": __version__,
            "docs": "/docs",
            "health": f"{settings.api_prefix}/health",
        }

    application.include_router(api_router, prefix=settings.api_prefix)
    return application


app = create_app()
