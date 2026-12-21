"""Isolated backend launcher for the Playwright end-to-end suite.

The launcher never reads ``DATABASE_URL`` and never imports the application
engine or session for setup. It requires an explicit, disposable
``TEST_DATABASE_URL``, validates it with the fail-closed guards in
``tests_pg.safety``, resets the public schema, applies Alembic migrations and
then serves the FastAPI app against that same validated test database on a
dedicated E2E port.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests_pg import harness, safety  # noqa: E402

DEFAULT_E2E_API_PORT = 8010
RESERVED_PORTS = frozenset({8000, 5173, 55156})
E2E_WEB_ORIGIN = "http://127.0.0.1:4173"


def require_test_database_target() -> safety.DatabaseTarget:
    raw = (os.environ.get(safety.TEST_DATABASE_URL_ENV) or "").strip()
    if not raw:
        raise SystemExit(
            "E2E backend requires TEST_DATABASE_URL to point at a disposable "
            "*_test database. Refusing to fall back to DATABASE_URL or the "
            "Founder live database."
        )
    return safety.assert_safe_test_database_url(raw)


def resolve_e2e_api_port() -> int:
    raw = (os.environ.get("E2E_API_PORT") or str(DEFAULT_E2E_API_PORT)).strip()
    try:
        port = int(raw)
    except ValueError as exc:
        raise SystemExit(f"Invalid E2E_API_PORT: {raw!r}") from exc
    if not 1024 <= port <= 65535:
        raise SystemExit(f"Refusing invalid E2E_API_PORT: {port}")
    if port in RESERVED_PORTS:
        raise SystemExit(
            f"Refusing reserved port {port} for E2E; use a dedicated test port "
            f"such as {DEFAULT_E2E_API_PORT}."
        )
    return port


def main() -> None:
    db_target = require_test_database_target()
    database_url = db_target.url
    port = resolve_e2e_api_port()

    target = harness.PgTarget(url=database_url, mode="external")
    harness.reset_public_schema(database_url)
    harness.require_success(
        harness.run_alembic(target, "upgrade", "head"), "upgrade head"
    )

    # The application subprocess is pointed explicitly at the validated test
    # database. DATABASE_URL from the caller is never consulted.
    os.environ["DATABASE_URL"] = database_url
    os.environ["AUTO_SEED"] = "true"
    os.environ["ENVIRONMENT"] = "e2e"
    os.environ["CORS_ORIGINS"] = f"{E2E_WEB_ORIGIN},http://localhost:4173"
    os.environ.pop(safety.TEST_DATABASE_URL_ENV, None)
    os.environ.pop(safety.TEST_MODE_ENV, None)

    os.chdir(BACKEND_DIR)
    import uvicorn

    print(
        f"GADA E2E backend: {db_target.host}:{db_target.port}/"
        f"{db_target.database} on http://127.0.0.1:{port}",
        flush=True,
    )
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
