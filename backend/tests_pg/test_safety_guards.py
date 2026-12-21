"""Proof tests for the fail-closed database safety guards."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests_pg import safety


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "sqlite:///./test_gad.db",
        "postgresql://postgres:postgres@127.0.0.1:5432/gad_test",
        "postgresql+psycopg2://postgres:postgres@127.0.0.1:5432/gad_test",
        "postgresql+psycopg://postgres:postgres@127.0.0.1:55156/gad_test",
        "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/gad",
        "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/postgres",
        "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/gad_prod",
        "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/gad_test_",
        "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/GAD_TEST",
        "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/gad_test?sslmode=disable",
        "postgresql+psycopg://postgres:postgres@10.0.0.5:5432/gad_test",
        "postgresql+psycopg://postgres:postgres@example.com:5432/gad_test",
        "postgresql+psycopg://postgres:postgres@127.0.0.1/gad_test",
        "postgresql+psycopg://postgres:postgres@127.0.0.1:70000/gad_test",
    ],
)
def test_external_url_guard_rejects_unsafe_targets(url: str) -> None:
    with pytest.raises(safety.UnsafeDatabaseError):
        safety.assert_safe_test_database_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://postgres:postgres@localhost:5432/gad_test",
        "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/gad_test",
        "postgresql+psycopg://postgres:postgres@127.0.0.1:65432/gad_test_ci1",
        "postgresql+psycopg://postgres:postgres@[::1]:5432/gad_test_smoke",
    ],
)
def test_external_url_guard_accepts_disposable_targets(url: str) -> None:
    target = safety.assert_safe_test_database_url(url)
    assert target.database.endswith("_test") or "_test_" in target.database
    assert target.port != safety.LIVE_PORT


@pytest.mark.parametrize("port", [55156, 0, -1, 65536, None, "5432", True])
def test_port_guard_rejects_live_and_invalid_ports(port) -> None:
    with pytest.raises(safety.UnsafeDatabaseError):
        safety.assert_safe_port(port)


@pytest.mark.parametrize("port", [5432, 5433, 55157, 65432])
def test_port_guard_accepts_other_ports(port: int) -> None:
    assert safety.assert_safe_port(port) == port


@pytest.mark.parametrize(
    "name",
    [
        ".pgdata-test",
        ".pgdata",
        ".pgdata-other",
        ".PGDATA-TEST",
    ],
)
def test_data_directory_guard_rejects_pgdata_names(tmp_path: Path, name: str) -> None:
    with pytest.raises(safety.UnsafeDatabaseError):
        safety.assert_safe_data_directory(tmp_path / name)


def test_plain_temp_data_directory_name_is_accepted(tmp_path: Path) -> None:
    disposable = tmp_path / "pgdata-test"
    assert safety.assert_safe_data_directory(disposable) == disposable.resolve()


def test_data_directory_guard_rejects_live_directory_anywhere(tmp_path: Path) -> None:
    with pytest.raises(safety.UnsafeDatabaseError, match="live"):
        safety.assert_safe_data_directory(tmp_path / ".pgdata-test")


def test_repository_local_paths_are_rejected() -> None:
    repo = safety.repository_root()
    for path in (
        repo,
        repo / ".pgdata-test",
        repo / ".pgdata",
        repo / "tmp" / "pgdata",
        repo / "backend" / "test-db",
    ):
        with pytest.raises(safety.UnsafeDatabaseError):
            safety.assert_outside_repository(path)


def test_system_temp_directory_is_accepted(tmp_path: Path) -> None:
    assert safety.assert_outside_repository(tmp_path) == tmp_path.resolve()
    disposable = tmp_path / "gada-pg-test-abcd1234"
    assert safety.assert_safe_data_directory(disposable) == disposable.resolve()


def test_missing_test_database_url_fails_closed() -> None:
    with pytest.raises(safety.UnsafeDatabaseError, match="TEST_DATABASE_URL"):
        safety.resolve_test_mode({})


def test_database_url_is_never_used_as_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(safety.TEST_DATABASE_URL_ENV, raising=False)
    monkeypatch.delenv(safety.TEST_MODE_ENV, raising=False)
    monkeypatch.setenv(
        safety.LIVE_DATABASE_URL_ENV,
        "postgresql+psycopg://postgres:postgres@127.0.0.1:55156/gad",
    )
    with pytest.raises(safety.UnsafeDatabaseError, match="TEST_DATABASE_URL"):
        safety.resolve_test_mode()
    with pytest.raises(safety.UnsafeDatabaseError, match="TEST_DATABASE_URL"):
        safety.resolve_test_mode(
            {
                safety.LIVE_DATABASE_URL_ENV: (
                    "postgresql+psycopg://postgres:postgres@127.0.0.1:55156/gad"
                )
            }
        )


def test_explicit_test_database_url_selects_external_mode() -> None:
    mode = safety.resolve_test_mode(
        {
            safety.TEST_DATABASE_URL_ENV: (
                "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/gad_test"
            )
        }
    )
    assert mode == "external"


def test_explicit_url_wins_over_ephemeral_flag() -> None:
    mode = safety.resolve_test_mode(
        {
            safety.TEST_DATABASE_URL_ENV: (
                "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/gad_test"
            ),
            safety.TEST_MODE_ENV: safety.EPHEMERAL_MODE,
        }
    )
    assert mode == "external"


def test_ephemeral_mode_requires_explicit_opt_in() -> None:
    assert (
        safety.resolve_test_mode({safety.TEST_MODE_ENV: safety.EPHEMERAL_MODE})
        == safety.EPHEMERAL_MODE
    )


@pytest.mark.parametrize("value", ["auto", "1", "true", "postgres", "external"])
def test_unknown_test_mode_is_rejected(value: str) -> None:
    with pytest.raises(safety.UnsafeDatabaseError):
        safety.resolve_test_mode({safety.TEST_MODE_ENV: value})


def test_unsafe_explicit_url_is_rejected_not_replaced_by_ephemeral() -> None:
    with pytest.raises(safety.UnsafeDatabaseError):
        safety.resolve_test_mode(
            {
                safety.TEST_DATABASE_URL_ENV: (
                    "postgresql+psycopg://postgres:postgres@127.0.0.1:55156/gad"
                ),
                safety.TEST_MODE_ENV: safety.EPHEMERAL_MODE,
            }
        )


def test_ephemeral_socket_url_is_validated_against_repository(
    tmp_path: Path,
) -> None:
    url = f"postgresql+psycopg://postgres:@/gad_test_abc123?host={tmp_path}"
    target = safety.assert_safe_ephemeral_database_url(url)
    assert target.socket_dir == tmp_path.resolve()
    assert target.database == "gad_test_abc123"

    repo_url = (
        f"postgresql+psycopg://postgres:@/gad_test_abc123"
        f"?host={safety.repository_root()}"
    )
    with pytest.raises(safety.UnsafeDatabaseError):
        safety.assert_safe_ephemeral_database_url(repo_url)


def test_local_server_url_allows_administrative_database_name() -> None:
    target = safety.assert_safe_local_server_url(
        "postgresql+psycopg://postgres:@127.0.0.1:65432/postgres"
    )
    assert target.database == "postgres"
    assert target.port == 65432


def test_harness_does_not_import_forbidden_modules() -> None:
    import ast

    tests_pg = Path(__file__).resolve().parent
    forbidden = ("app.database", "app.main", "scripts")
    for path in sorted(tests_pg.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            else:
                continue
            for module in modules:
                for banned in forbidden:
                    assert module != banned and not module.startswith(
                        f"{banned}."
                    ), f"{path.name} imports forbidden module {module!r}"
