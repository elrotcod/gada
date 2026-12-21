"""Fixtures for the isolated PostgreSQL integration suite.

The suite never imports ``app.database`` or ``scripts.dev``. It builds its own
engine and sessions, and every test runs inside a savepoint that is rolled back
so the session database stays empty between tests.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.services.seed import seed_if_empty, seed_master_data
from tests_pg import harness, safety


@pytest.fixture(scope="session")
def pg_target() -> Iterator[harness.PgTarget]:
    mode = safety.resolve_test_mode()
    if mode == safety.EPHEMERAL_MODE:
        target = harness.start_ephemeral_target()
    else:
        explicit = os.environ[safety.TEST_DATABASE_URL_ENV]
        url = safety.assert_safe_test_database_url(explicit).url
        harness.reset_public_schema(url)
        target = harness.PgTarget(url=url, mode="external")

    try:
        harness.require_success(
            harness.run_alembic(target, "upgrade", "head"), "upgrade head"
        )
        engine = create_engine(target.url, pool_pre_ping=True)
        try:
            with engine.connect() as connection:
                revision = connection.scalar(
                    text("SELECT version_num FROM alembic_version")
                )
        finally:
            engine.dispose()
        assert revision == harness.HEAD_REVISION, (
            f"Expected Alembic head {harness.HEAD_REVISION}, got {revision!r} "
            f"on {harness.describe_target(target)}"
        )
        yield target
    finally:
        harness.cleanup_target(target)


@pytest.fixture(scope="session")
def pg_engine(pg_target: harness.PgTarget) -> Iterator[Engine]:
    engine = create_engine(pg_target.url, pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db(pg_engine: Engine) -> Iterator[Session]:
    connection = pg_engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture()
def seeded_db(db: Session) -> Session:
    assert seed_if_empty(db) is True, "Expected an empty integration database"
    seed_master_data(db)
    db.commit()
    # Mirror a fresh request session: the application's SessionLocal uses
    # expire_on_commit=False, so relationship collections cached during seeding
    # must be dropped before tests read the hierarchy back.
    db.expire_all()
    return db
