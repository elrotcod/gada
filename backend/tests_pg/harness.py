"""Support helpers for the isolated PostgreSQL integration suite."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import create_engine, text

from tests_pg import safety

BACKEND_DIR = Path(__file__).resolve().parents[1]
HEAD_REVISION = "7a1c2e9d4b30"
ALEMBIC_TIMEOUT_SECONDS = 180


@dataclass
class PgTarget:
    url: str
    mode: str
    server: Any | None = None
    base_dir: Path | None = None
    database: str | None = None


def rewrite_driver(url: str) -> str:
    """Force the psycopg (v3) driver pinned by requirements.txt."""

    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def validate_target_url(url: str, mode: str) -> None:
    if mode == safety.EPHEMERAL_MODE:
        safety.assert_safe_ephemeral_database_url(url)
    else:
        safety.assert_safe_test_database_url(url)


def run_alembic(target: PgTarget, *args: str) -> subprocess.CompletedProcess[str]:
    """Run Alembic against the target, overriding the application URL."""

    validate_target_url(target.url, target.mode)
    env = os.environ.copy()
    env["DATABASE_URL"] = target.url
    env["AUTO_SEED"] = "false"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop(safety.TEST_DATABASE_URL_ENV, None)
    env.pop(safety.TEST_MODE_ENV, None)
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", *args],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=ALEMBIC_TIMEOUT_SECONDS,
        check=False,
    )


def require_success(
    result: subprocess.CompletedProcess[str], action: str
) -> subprocess.CompletedProcess[str]:
    if result.returncode != 0:
        raise AssertionError(
            f"alembic {action} failed with exit code {result.returncode}\n"
            f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )
    return result


def reset_public_schema(url: str) -> None:
    """Reset an externally supplied disposable database to an empty schema."""

    safety.assert_safe_test_database_url(url)
    engine = create_engine(url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
    finally:
        engine.dispose()


def create_database(admin_url: str, database: str) -> None:
    safety.assert_safe_database_name(database)
    safety.assert_safe_local_server_url(admin_url)
    engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{database}"'))
    finally:
        engine.dispose()


def start_ephemeral_target() -> PgTarget:
    """Start a throwaway PostgreSQL 16 server in the OS temporary directory."""

    import pgserver

    base_dir = Path(tempfile.mkdtemp(prefix="gada-pg-test-"))
    safety.assert_outside_repository(base_dir)
    data_dir = base_dir / "pgdata"
    data_dir.mkdir()
    safety.assert_safe_data_directory(data_dir)

    server = pgserver.get_server(data_dir, cleanup_mode="delete")
    try:
        admin_url = rewrite_driver(server.get_uri())
        safety.assert_safe_local_server_url(admin_url)
        database = f"gad_test_{uuid.uuid4().hex[:8]}"
        safety.assert_safe_database_name(database)
        create_database(admin_url, database)
        url = rewrite_driver(server.get_uri(database=database))
        safety.assert_safe_ephemeral_database_url(url)
        return PgTarget(
            url=url,
            mode=safety.EPHEMERAL_MODE,
            server=server,
            base_dir=base_dir,
            database=database,
        )
    except Exception:
        server.cleanup()
        shutil.rmtree(base_dir, ignore_errors=True)
        raise


def cleanup_target(target: PgTarget) -> None:
    if target.server is not None:
        target.server.cleanup()
    if target.base_dir is not None:
        shutil.rmtree(target.base_dir, ignore_errors=True)


def describe_target(target: PgTarget) -> str:
    """Return a safe, password-free description for test output."""

    parts = urlsplit(target.url)
    host = parts.hostname or "socket"
    port = parts.port or "-"
    return f"mode={target.mode} host={host} port={port} database={parts.path.lstrip('/')}"
