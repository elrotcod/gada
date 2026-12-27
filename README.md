# GADA — Global Aurvin Drilling Activity

GADA is an independent, multi-user drilling activity planning application. It combines a hierarchical asset view (Region → Country → Customer → Rig → Project) with a company-coloured operational Gantt, built on a shared PostgreSQL database. The Gantt is a core feature; the product is the drilling activity workspace.

> **Status:** GADA 1.0.0 operational release (2026-12-27), local workstation deployment. The operational database `gad` holds 24 activities (14 SAMPLE, 2 ADI, 8 Founder-approved OFI activities) plus the seeded master directory and the OFI placeholder masters (rig `UNASSIGNED` gives 58 rigs total; service company `UNASSIGNED`; service type `NOT_RECORDED`). Startup, backup, restore, configuration/secret handling, and the verified release record are in [`docs/PRODUCTION_OPERATIONS.md`](docs/PRODUCTION_OPERATIONS.md). GADA is a separate repository, source tree and database from ADI. It does not read, modify or depend on ADI source code.

## What GADA includes

- **Hierarchical navigation:** expandable Region → Country → Customer → Rig → Project tree with activity counts at every level.
- **Company-coloured Gantt:** one bar per linked service company activity window, with ML / MWD / LWD / DD / Others grouped inside the bar.
- **Timeline controls:** Week, Month, Quarter and Year views, zoom, horizontal scrolling, today marker and sticky labels/headers.
- **Editing:** create, edit and delete activity windows; drag bars to move and drag handles to resize; optimistic date updates with rollback on failure.
- **Notes beneath bars:** operational context is visible directly under each bar.
- **Search and filters:** free-text search plus GADA status, service company and service type filters.
- **Master directories:** drilling rigs, customers/operators, rig owners/drilling contractors, oilfield service companies and service types. Records carry a website, source URL, verification status (`VERIFIED`, `PARTIALLY_VERIFIED`, `UNVERIFIED`) and last-verified date.
- **Master data management:** a **Master data** header dialog manages Customers / operators, Rigs and Projects in dedicated tabs with searchable lists, Add/Edit, explicit Activate/Deactivate and duplicate-name/code protection. Master records are never deleted; edits that would break existing rig/project/activity links are rejected by the API.
- **Searchable master selectors:** the New and Edit Activity form searches customers/operators, rigs (name/owner/contractor/type/location) and projects (name/code/description), retains currently linked records on edit, supports multiple service companies per activity and validates selected services against the union of those companies' configured offerings.
- **Controlled quick-add:** add a customer, rig or company from inside the form. New records default to `UNVERIFIED`, and the backend rejects duplicate names instead of silently forking the directory.
- **Hybrid source model:** Source System, External Source ID, Last Synced At, Source Version, source status/confidence, GADA Activity ID (`gad_activity_id`, `GAD-` prefix retained for compatibility), sync status and field-level override tracking.
- **Prepared ADI integration:** inbound queue endpoint, unique `Source System + External Source ID`, duplicate detection and conflict-aware foundations. No outbound ADI connection is active.
- **Responsive UI:** desktop, laptop and tablet layouts, with a mobile off-canvas navigation drawer and bottom-sheet dialogs.

The seed covers Australia, the 8 Founder-approved New Zealand master-data records (7 customers and 1 rig owner), and a regional directory and rig increment for the Middle East, Asia and South-East Asia: 25 countries, 61 customers/operators, 30 rig owners/contractors and 57 rigs (including 46 regional rigs from official Shelf Drilling, PV Drilling, Borr Drilling, Aban Offshore, Japan Drilling and Apexindo fleet pages). 12 regional customers, 9 regional contractors and 28 regional rigs are `PARTIALLY_VERIFIED` because the official source was blocked/unreachable, dynamically loaded, or did not confirm a rig's current location/contract; the gap is recorded in each record's notes and no unconfirmed values are invented. No regional projects or activity windows are seeded (no fabricated schedules), no NZ rigs or unapproved candidates are seeded, and large dynamic or unavailable contractor fleet listings (for example ADNOC Drilling, ARO Drilling, ADES, COSL, Abraj, KDC, Velesto, Vantris, Jindal and PDSI) are listed without rigs. Existing ADI-labelled sample activity rows remain demonstrations of the hybrid model, not live ADI data.

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite 8, custom SVG/CSS Gantt renderer |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 16 |
| Tests | pytest + FastAPI TestClient (isolated SQLite tests); isolated PostgreSQL integration suite; Playwright Chromium E2E |

## Quick start

### 1. PostgreSQL

Either use Docker:

```powershell
docker compose up -d postgres
# Optional: only needed to override defaults
Copy-Item .env.example .env
```

Or use the zero-install embedded PostgreSQL launcher (recommended when Docker is unavailable):

```powershell
cd backend
..\.venv\Scripts\python.exe scripts\dev.py
```

The launcher starts a local `pgserver` instance, runs Alembic, and serves the API on `http://127.0.0.1:8000`.

### 2. Backend

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements-dev.txt

cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

OpenAPI documentation: <http://127.0.0.1:8000/docs>

The database URL must use the SQLAlchemy psycopg prefix:

```text
postgresql+psycopg://postgres:postgres@localhost:5432/gad
```

### 3. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open <http://127.0.0.1:5173>. Vite proxies `/api` to `http://127.0.0.1:8000`.

## Verification

```powershell
# Backend SQLite suite
cd backend
..\.venv\Scripts\python.exe -m pytest tests -q

# Backend PostgreSQL integration suite (throwaway local PostgreSQL 16)
$env:GADA_PG_TEST_MODE = "ephemeral"
..\.venv\Scripts\python.exe -m pytest tests_pg -q
Remove-Item Env:GADA_PG_TEST_MODE

# Frontend
cd frontend
npm run build
npm run lint

# Playwright Chromium E2E (requires an explicit disposable *_test database)
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:postgres@127.0.0.1:5432/gad_e2e_test"
$env:VITE_API_BASE_URL = "http://127.0.0.1:8010/api/v1"
npx playwright install chromium
npm run test:e2e
Remove-Item Env:TEST_DATABASE_URL
Remove-Item Env:VITE_API_BASE_URL
```

Current validation result (GADA 1.0.0, 2026-12-27): **backend 50/50 SQLite tests passing; PostgreSQL integration 85/85 tests passing; Alembic metadata drift check clean; frontend lint 0 errors and production build passing; Playwright Chromium E2E 16/16 passing against an isolated disposable PostgreSQL test database** (one upstream Starlette/httpx deprecation warning and non-blocking oxlint style warnings). See [`docs/PRODUCTION_OPERATIONS.md`](docs/PRODUCTION_OPERATIONS.md) for the full release verification record.

### PostgreSQL integration tests

The isolated suite lives in `backend/tests_pg/` and never imports the application engine or the local `scripts/dev.py` launcher. It fails closed unless either:

- `TEST_DATABASE_URL` points to an explicit loopback test database whose name ends in `_test` or `_test_<suffix>` (used by CI with a `postgres:16-alpine` service container and database `gad_test`), or
- `GADA_PG_TEST_MODE=ephemeral` starts a throwaway PostgreSQL 16 server via `pgserver` in the OS temporary directory on a random port.

The guards refuse port `55156`, `.pgdata-test`, any `.pgdata*` directory, repository-local data directories, non-test database names, and any fallback to `DATABASE_URL`. Each test runs inside a rolled-back savepoint so the database stays empty between tests.

The five ORM `verification_status` columns declare the same `'UNVERIFIED'` database server default as migration `7a1c2e9d4b30`, so `alembic upgrade head` followed by `alembic check` reports zero metadata drift on a fresh PostgreSQL 16 database.

### Continuous integration

GitHub Actions runs the CI workflow (`.github/workflows/ci.yml`) on every push to `main` and every pull request targeting `main`. It uses least-privilege permissions (`contents: read`), requires no secrets, and cancels superseded runs on the same ref.

| Job | Runner | Validation steps |
| --- | --- | --- |
| Backend tests | `ubuntu-latest`, Python 3.11 | Install `backend/requirements-dev.txt`, then run `python -m pytest tests -q` from `backend/` against the isolated SQLite test database (50 tests). |
| Backend PostgreSQL integration | `ubuntu-latest`, Python 3.11, `postgres:16-alpine` service (`gad_test`) | Install `backend/requirements-dev.txt`, then run `python -m pytest tests_pg -q` from `backend/` with an explicit `TEST_DATABASE_URL` and a `pg_isready` health check. |
| Frontend lint and build | `ubuntu-latest`, Node 24 | `npm ci`, `npm run lint` (0 errors), and `npm run build` (`tsc -b && vite build`) from `frontend/`. |
| Frontend Playwright E2E | `ubuntu-latest`, Python 3.11, Node 24, `postgres:16-alpine` service (`gad_e2e_test`) | Install backend and frontend dependencies, `npx playwright install --with-deps chromium`, then `npm run test:e2e` from `frontend/` against the dedicated test database and ports; failure-only Playwright artifacts are uploaded for 7 days. |

### Playwright end-to-end tests

The Stage 3 browser suite lives in `frontend/e2e/` and runs Chromium only via `npm run test:e2e` (`@playwright/test`). It starts its own isolated backend on `127.0.0.1:8010` and Vite dev server on `127.0.0.1:4173`; it never uses the live application ports (`8000`, `5173`) or the Founder PostgreSQL port (`55156`).

Safety is enforced at every layer:

- `TEST_DATABASE_URL` is mandatory and must use `postgresql+psycopg://`, loopback host, explicit non-reserved port and a database name ending in `_test` or `_test_<suffix>`; there is no fallback to `DATABASE_URL`.
- `backend/scripts/e2e_server.py` resets the public schema, applies Alembic migrations and serves the app against that validated test database with the application engine created inside the server process.
- `VITE_API_BASE_URL` must match `http://127.0.0.1:8010/api/v1`; the Playwright fixture also aborts and fails any request to a non-loopback host or a live-service port.
- A global teardown invokes `backend/scripts/e2e_cleanup.py` with the validated test database to remove leftover `E2E-*` activities. Playwright uses one worker, no retries, failure-only screenshots/traces and video off.

The suite covers startup/API health, the 57-rig hierarchy (57 total, 19 assigned, 38 unassigned, no duplicates), Master Data directories and Rig Owner search/country/verification filters, and the full activity create → edit → reload persistence → delete lifecycle using unique titles.

## API surface

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/v1/health` | Health and database readiness |
| GET | `/api/v1/bootstrap` | Reference data, hierarchy, companies, service taxonomy |
| GET | `/api/v1/hierarchy/tree` | Region → project tree with activity counts |
| GET/POST | `/api/v1/activities` | List/filter and create activity windows |
| GET/PATCH/PUT/DELETE | `/api/v1/activities/{id}` | Read, edit and delete an activity |
| GET | `/api/v1/activities/{id}/overrides` | Field-level override history |
| GET/POST | `/api/v1/companies` | Company directory |
| PATCH/DELETE | `/api/v1/companies/{id}` | Update colours/services or delete safely |
| GET/POST | `/api/v1/rig-owners` | Rig owners / drilling contractors (search by `q`, `country_id`) |
| GET/POST | `/api/v1/customers` | Customers / operators (search by `q`, `country_id`) |
| PATCH | `/api/v1/customers/{id}` | Update customer/operator details and active state (relationship-safe) |
| GET/POST | `/api/v1/rigs` | Drilling rigs (search by `q`, `country_id`, `customer_id`, `rig_owner_id`) |
| PATCH | `/api/v1/rigs/{id}` | Update drilling rig details and active state (relationship-safe) |
| GET/POST | `/api/v1/projects` | Projects linked to a rig and customer (search by `q`, `rig_id`, `customer_id`) |
| PATCH | `/api/v1/projects/{id}` | Update project details and active state (relationship-safe) |
| GET/POST | `/api/v1/service-types` | Service taxonomy |
| GET | `/api/v1/source-systems` | Registered sources |
| GET/POST | `/api/v1/integrations/incoming` | Prepared ADI/external ingestion queue |

Master `POST` endpoints return `409 Conflict` when a normalised duplicate name already exists; customer, rig and project duplicate checks are case-insensitive for both names and codes. Activities accept `service_company_ids` for multiple companies while `service_company_id` remains the primary company. Customers, rigs and projects expose `PATCH` only (no delete endpoints), and relationship-breaking changes return `409`/`422` with a clear reason.

Integration routes optionally require `X-API-Key` when `INTEGRATION_API_KEY` is configured.

## Project structure

```text
Global-Aurvin-Drilling-Gantt/
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI routers
│   │   ├── models/           # SQLAlchemy models
│   │   ├── services/         # CRUD, overrides, seed, integration logic
│   │   ├── schemas.py        # Pydantic request/response contracts
│   │   ├── enums.py          # Status, sync, service group enums
│   │   └── main.py           # App factory, lifespan seed, middleware
│   ├── alembic/              # Migrations
│   ├── scripts/dev.py        # Embedded PostgreSQL + migrate + serve
│   ├── scripts/e2e_server.py # Isolated E2E backend launcher
│   ├── scripts/e2e_cleanup.py# E2E leftover-activity cleanup
│   ├── tests/                # API and integration-foundation tests
│   └── tests_pg/             # Isolated PostgreSQL integration suite
├── frontend/
│   ├── e2e/                  # Playwright Chromium journeys + safety guards
│   ├── playwright.config.ts  # Dedicated E2E ports/env and web servers
│   └── src/
│       ├── components/       # Gantt, sidebar, toolbar, modals
│       ├── styles/           # Design system and responsive layout
│       ├── api.ts            # Typed API client
│       ├── ganttUtils.ts     # Timeline ranges and scale segments
│       └── App.tsx           # Application state and orchestration
├── docs/                     # Architecture and roadmap decisions
├── docker-compose.yml
├── .env.example
└── README.md
```

## Current boundaries

Intentionally **not implemented yet**:

- Remaining global master-directory coverage: Americas, Europe, Africa and Central Asia are not seeded; contractors with dynamic or unreachable fleet listings seed directory records only, and regional rig locations/contracts marked `PARTIALLY_VERIFIED` still need confirmation.
- User login, RBAC and per-user audit trails.
- A live ADI sync worker or outbound ADI calls.
- Advanced competitive-intelligence analytics.
- Cloud/VPS deployment manifests and production hardening.

The schema and integration queue are prepared for these next phases. See:

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/MASTER_DATA.md`](docs/MASTER_DATA.md)
- [`docs/ADI_INTEGRATION.md`](docs/ADI_INTEGRATION.md)
- [`docs/GANTT_LIBRARY_DECISION.md`](docs/GANTT_LIBRARY_DECISION.md)
- [`docs/SECURITY_AND_ANALYTICS_ROADMAP.md`](docs/SECURITY_AND_ANALYTICS_ROADMAP.md)
