"""Test configuration: isolated SQLite DB, FastAPI TestClient."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ["DATABASE_URL"] = "sqlite:///./test_gad.db"
os.environ["AUTO_SEED"] = "false"

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from app.services.seed import seed_if_empty  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    db_path = Path("test_gad.db")
    if db_path.exists():
        db_path.unlink()
    Base.metadata.create_all(engine)
    db = SessionLocal()
    assert seed_if_empty(db)
    db.close()
    yield
    engine.dispose()
    if db_path.exists():
        db_path.unlink()


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def sample_activities(client):
    response = client.get("/api/v1/activities")
    assert response.status_code == 200
    return response.json()
