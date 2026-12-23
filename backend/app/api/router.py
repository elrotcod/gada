"""API router composition."""

from fastapi import APIRouter

from app.api import activities, health, integrations, reference, reports

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(reference.router)
api_router.include_router(activities.router)
api_router.include_router(reports.router)
api_router.include_router(integrations.router)
