"""Run a local PostgreSQL server with pgserver, migrate, seed and serve API.

This is a zero-install development convenience. Production/shared deployments
must use a managed/central PostgreSQL instance via DATABASE_URL.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pgserver
import psycopg

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
PGDATA = ROOT_DIR / ".pgdata"


def ensure_database() -> str:
    PGDATA.parent.mkdir(parents=True, exist_ok=True)
    server = pgserver.get_server(PGDATA, cleanup_mode=None)
    admin_uri = server.get_uri()
    gad_uri = server.get_uri(database="gad")

    with psycopg.connect(admin_uri, autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = 'gad'"
        ).fetchone()
        if not exists:
            conn.execute("CREATE DATABASE gad")

    # SQLAlchemy uses the psycopg (v3) dialect prefix.
    return gad_uri.replace("postgresql://", "postgresql+psycopg://", 1)


def main() -> None:
    database_url = ensure_database()
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    env.setdefault("AUTO_SEED", "true")

    print(f"GADA development PostgreSQL: {database_url}", flush=True)
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
    )

    reload = "--reload" in sys.argv
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        os.environ.get("API_PORT", "8000"),
    ]
    if reload:
        cmd.append("--reload")
    os.chdir(BACKEND_DIR)
    os.execvpe(sys.executable, cmd, env)


if __name__ == "__main__":
    main()
