"""Fail-closed safety guards for the PostgreSQL integration suite.

Nothing in this module imports the application engine (``app.database``) or the
local ``scripts.dev`` launcher. The guards are intentionally strict: when a
target cannot be proven disposable and isolated they raise instead of guessing.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

TEST_DATABASE_URL_ENV = "TEST_DATABASE_URL"
TEST_MODE_ENV = "GADA_PG_TEST_MODE"
EPHEMERAL_MODE = "ephemeral"
LIVE_DATABASE_URL_ENV = "DATABASE_URL"

LIVE_PORT = 55156
LIVE_DATA_DIR_NAME = ".pgdata-test"
LOCAL_DATA_DIR_PREFIX = ".pgdata"
ALLOWED_SCHEME = "postgresql+psycopg"
ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
TEST_DATABASE_RE = re.compile(r"^[a-z][a-z0-9_]*_test(?:_[a-z0-9]+)?$")


class UnsafeDatabaseError(RuntimeError):
    """Raised when a database target cannot be proven disposable and isolated."""


@dataclass(frozen=True)
class DatabaseTarget:
    url: str
    database: str
    host: str | None
    port: int | None
    socket_dir: Path | None = None


def repository_root() -> Path:
    """Return the repository root without importing application code."""

    return Path(__file__).resolve().parents[2]


def assert_outside_repository(path: str | Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    repo = repository_root()
    try:
        resolved.relative_to(repo)
    except ValueError:
        return resolved
    raise UnsafeDatabaseError(
        f"Refusing repository-local database path: {resolved}"
    )


def assert_safe_data_directory(path: str | Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    name = resolved.name.lower()
    if name == LIVE_DATA_DIR_NAME:
        raise UnsafeDatabaseError(
            f"Refusing the Founder live PostgreSQL data directory: {resolved}"
        )
    if name.startswith(LOCAL_DATA_DIR_PREFIX):
        raise UnsafeDatabaseError(
            f"Refusing a .pgdata* data directory: {resolved}"
        )
    return resolved


def assert_safe_port(port: int | None) -> int:
    if port is None:
        raise UnsafeDatabaseError(
            "A database port is required; refusing to assume a default."
        )
    if isinstance(port, bool) or not isinstance(port, int):
        raise UnsafeDatabaseError(f"Invalid database port: {port!r}")
    if not 1 <= port <= 65535:
        raise UnsafeDatabaseError(f"Invalid database port: {port}")
    if port == LIVE_PORT:
        raise UnsafeDatabaseError(
            f"Refusing the Founder live PostgreSQL port {LIVE_PORT}."
        )
    return port


def assert_safe_database_name(name: str) -> str:
    if not name:
        raise UnsafeDatabaseError("A database name is required.")
    if name != name.lower():
        raise UnsafeDatabaseError(
            f"Test database names must be lowercase: {name!r}"
        )
    if not TEST_DATABASE_RE.match(name):
        raise UnsafeDatabaseError(
            f"Refusing database {name!r}: test databases must end in "
            "_test or _test_<suffix>."
        )
    return name


def _split_url(url: str):
    if not url or not url.strip():
        raise UnsafeDatabaseError("A PostgreSQL URL is required.")
    parts = urlsplit(url.strip())
    if parts.scheme != ALLOWED_SCHEME:
        raise UnsafeDatabaseError(
            f"Refusing URL scheme {parts.scheme!r}; use {ALLOWED_SCHEME!r}."
        )
    if parts.fragment:
        raise UnsafeDatabaseError("Refusing a URL with a fragment.")
    return parts


def _database_from_path(parts, *, require_test_database: bool) -> str:
    database = parts.path.lstrip("/")
    if not database or "/" in database:
        raise UnsafeDatabaseError(
            f"Refusing URL with an invalid database path: {parts.geturl()!r}"
        )
    if require_test_database:
        assert_safe_database_name(database)
    return database


def _tcp_target(parts, url: str, database: str) -> DatabaseTarget:
    host = (parts.hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        raise UnsafeDatabaseError(
            f"Refusing non-loopback PostgreSQL host: {host!r}"
        )
    try:
        port = parts.port
    except ValueError as exc:
        raise UnsafeDatabaseError(f"Invalid port in URL: {url!r}") from exc
    port = assert_safe_port(port)
    return DatabaseTarget(
        url=url, database=database, host=host, port=port
    )


def _socket_target(parts, url: str, database: str) -> DatabaseTarget:
    query = parse_qs(parts.query, keep_blank_values=True)
    if set(query) != {"host"}:
        raise UnsafeDatabaseError(
            "A socket URL may only carry a single 'host' query parameter."
        )
    values = query["host"]
    if len(values) != 1 or not values[0]:
        raise UnsafeDatabaseError("A socket URL requires exactly one host directory.")
    socket_dir = Path(values[0]).expanduser().resolve()
    assert_safe_data_directory(socket_dir)
    assert_outside_repository(socket_dir)
    return DatabaseTarget(
        url=url,
        database=database,
        host=None,
        port=None,
        socket_dir=socket_dir,
    )


def assert_safe_test_database_url(url: str) -> DatabaseTarget:
    """Validate an externally supplied test database URL (CI service container)."""

    parts = _split_url(url)
    if parts.query:
        raise UnsafeDatabaseError(
            "An external TEST_DATABASE_URL must not contain query parameters."
        )
    database = _database_from_path(parts, require_test_database=True)
    return _tcp_target(parts, url, database)


def assert_safe_ephemeral_database_url(url: str) -> DatabaseTarget:
    """Validate a URL generated for a throwaway local PostgreSQL server."""

    parts = _split_url(url)
    database = _database_from_path(parts, require_test_database=True)
    if parts.hostname:
        if parts.query:
            raise UnsafeDatabaseError(
                "A TCP test URL must not contain query parameters."
            )
        return _tcp_target(parts, url, database)
    return _socket_target(parts, url, database)


def assert_safe_local_server_url(url: str) -> DatabaseTarget:
    """Validate a local server URL whose database may be administrative."""

    parts = _split_url(url)
    database = _database_from_path(parts, require_test_database=False)
    if parts.hostname:
        if parts.query:
            raise UnsafeDatabaseError(
                "A TCP server URL must not contain query parameters."
            )
        return _tcp_target(parts, url, database)
    return _socket_target(parts, url, database)


def resolve_test_mode(env: Mapping[str, str] | None = None) -> str:
    """Return ``external`` or ``ephemeral``, or fail closed.

    ``TEST_DATABASE_URL`` always wins. ``DATABASE_URL`` is never consulted, so a
    developer shell pointing at the Founder live database cannot leak into the
    integration suite.
    """

    env = os.environ if env is None else env
    explicit = (env.get(TEST_DATABASE_URL_ENV) or "").strip()
    mode = (env.get(TEST_MODE_ENV) or "").strip().lower()

    if explicit:
        assert_safe_test_database_url(explicit)
        return "external"
    if mode == EPHEMERAL_MODE:
        return EPHEMERAL_MODE
    if mode:
        raise UnsafeDatabaseError(
            f"Unsupported {TEST_MODE_ENV}={mode!r}; only {EPHEMERAL_MODE!r} "
            "is allowed."
        )
    raise UnsafeDatabaseError(
        f"{TEST_DATABASE_URL_ENV} is not set. Refusing to fall back to "
        f"{LIVE_DATABASE_URL_ENV} or the Founder environment. Set "
        f"{TEST_DATABASE_URL_ENV} to a disposable *_test URL, or set "
        f"{TEST_MODE_ENV}={EPHEMERAL_MODE} to start a throwaway local "
        "PostgreSQL server."
    )
