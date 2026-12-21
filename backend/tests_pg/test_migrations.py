"""Alembic migration and metadata checks against a fresh PostgreSQL database."""

from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.models import Base
from tests_pg import harness


def test_alembic_upgrade_head_is_recorded(pg_engine: Engine) -> None:
    with pg_engine.connect() as connection:
        revision = connection.scalar(
            text("SELECT version_num FROM alembic_version")
        )
    assert revision == harness.HEAD_REVISION


def test_all_model_tables_exist(pg_engine: Engine) -> None:
    existing = set(inspect(pg_engine).get_table_names())
    missing = set(Base.metadata.tables) - existing
    assert not missing, f"Missing migrated tables: {sorted(missing)}"


def test_alembic_check_reports_no_metadata_drift(
    pg_target: harness.PgTarget,
) -> None:
    result = harness.run_alembic(pg_target, "check")
    assert result.returncode == 0, (
        f"alembic check reported metadata drift:\n"
        f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
