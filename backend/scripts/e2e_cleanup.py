"""Global Playwright teardown cleanup for isolated E2E databases.

Deletes any leftover activity windows whose title starts with ``E2E-`` using a
private SQLAlchemy engine built from the validated ``TEST_DATABASE_URL``. The
live application engine/session is never imported, and the guards refuse any
target that is not a disposable ``*_test`` database.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine, func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models import ActivityWindow  # noqa: E402
from tests_pg import safety  # noqa: E402

E2E_TITLE_PREFIX = "E2E-%"


def require_test_database_url() -> str:
    raw = (os.environ.get(safety.TEST_DATABASE_URL_ENV) or "").strip()
    if not raw:
        raise SystemExit(
            "E2E cleanup requires TEST_DATABASE_URL. Refusing to fall back to "
            "DATABASE_URL or the Founder live database."
        )
    return safety.assert_safe_test_database_url(raw).url


def main() -> None:
    database_url = require_test_database_url()
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with Session(engine) as session:
            leftovers = list(
                session.scalars(
                    select(ActivityWindow).where(
                        ActivityWindow.title.like(E2E_TITLE_PREFIX)
                    )
                )
            )
            for activity in leftovers:
                session.delete(activity)
            session.commit()
            remaining = (
                session.scalar(
                    select(func.count(ActivityWindow.id)).where(
                        ActivityWindow.title.like(E2E_TITLE_PREFIX)
                    )
                )
                or 0
            )
    finally:
        engine.dispose()

    if remaining:
        raise SystemExit(
            f"E2E cleanup failed: {remaining} E2E-* activity window(s) remain."
        )
    print(
        "E2E cleanup complete: removed "
        f"{len(leftovers)} leftover E2E-* activity window(s); none remain."
    )


if __name__ == "__main__":
    main()
