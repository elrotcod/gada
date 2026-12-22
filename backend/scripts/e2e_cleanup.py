"""Global Playwright teardown cleanup for isolated E2E databases.

Deletes any leftover ``E2E-`` activity windows and ``E2E-``-prefixed master
records using a private SQLAlchemy engine built from the validated
``TEST_DATABASE_URL``. The live application engine/session is never imported,
and the guards refuse any target that is not a disposable ``*_test`` database.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine, delete, func, or_, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models import (  # noqa: E402
    ActivityWindow,
    Customer,
    Project,
    Rig,
    ServiceCompany,
    activity_service_companies,
    company_service_types,
)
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
    removed_masters = 0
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
            session.flush()

            for model in (Project, Rig, Customer):
                result = session.execute(
                    delete(model).where(
                        or_(
                            model.name.like(E2E_TITLE_PREFIX),
                            model.code.like(E2E_TITLE_PREFIX),
                        )
                    )
                )
                removed_masters += result.rowcount or 0

            e2e_company_ids = select(ServiceCompany.id).where(
                or_(
                    ServiceCompany.name.like(E2E_TITLE_PREFIX),
                    ServiceCompany.code.like(E2E_TITLE_PREFIX),
                )
            )
            session.execute(
                delete(activity_service_companies).where(
                    activity_service_companies.c.company_id.in_(e2e_company_ids)
                )
            )
            session.execute(
                delete(company_service_types).where(
                    company_service_types.c.company_id.in_(e2e_company_ids)
                )
            )
            company_result = session.execute(
                delete(ServiceCompany).where(
                    or_(
                        ServiceCompany.name.like(E2E_TITLE_PREFIX),
                        ServiceCompany.code.like(E2E_TITLE_PREFIX),
                    )
                )
            )
            removed_masters += company_result.rowcount or 0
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
        f"{len(leftovers)} leftover E2E-* activity window(s) and "
        f"{removed_masters} E2E-* master record(s); none remain."
    )


if __name__ == "__main__":
    main()
