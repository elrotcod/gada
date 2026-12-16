# GADA Architecture

## 1. Principles

1. **Independent product.** GADA has its own repository, backend, frontend, schema and migrations. It never imports, edits or reads ADI source code.
2. **Shared, multi-user data.** The operational plan is centralised in PostgreSQL so multiple browser users see the same plan. Phase 1 runs locally; the same architecture is deployment-ready for a future VPS/cloud PostgreSQL instance.
3. **Browser-first.** GADA is a responsive web application, not a desktop/Electron/Tauri app.
4. **Local truth is preserved.** A source may propose changes, but manually verified GADA fields are recorded as overrides and are never silently replaced.
5. **GADA status is separate from source status.** `CONFIRMED / PLANNED / PROPOSED / WATCHLIST` is GADA's review workflow. `source_status` is free text owned by the upstream system.

## 2. System context

```text
Browser (React + TypeScript + Vite)
        │  JSON over /api/v1
        ▼
FastAPI application
  ├── routers      HTTP contracts, query validation
  ├── services     business rules, overrides, queue logic
  └── models       SQLAlchemy ORM
        │
        ▼
PostgreSQL (shared operational database)

Future: ADI / partner system ──► inbound queue endpoint ──► review/apply worker
```

Phase 1 has no outbound ADI calls and no background sync worker. The queue and source metadata are prepared so that integration can be added without redesigning the activity model.

## 3. Frontend architecture

| Area | Responsibility |
| --- | --- |
| `App.tsx` | Loads bootstrap + activities, owns selection, filters, view/zoom, modal state, optimistic updates and toasts |
| `components/Sidebar.tsx` | Five-level expandable hierarchy with counts and selection |
| `components/Toolbar.tsx` | Breadcrumb, status/company/service filters, search, view and zoom controls |
| `components/GanttChart.tsx` | Custom timeline renderer: sticky labels/header, company groups, bars, notes, today marker, drag/resize |
| `components/ActivityModal.tsx` | Cascading hierarchy selects, service chips, source metadata, override history, create/edit/delete |
| `components/CompanyManager.tsx` | Company colours, service offerings, active toggle, safe delete |
| `styles/` | Design tokens, shell/layout, Gantt, dialogs, company manager, feedback, responsive rules |
| `api.ts` | Typed fetch client and query-string construction |
| `ganttUtils.ts` | Range calculation and primary/secondary scale segments |

### Data flow

1. `GET /bootstrap` supplies reference data, the hierarchy tree, company directory, service taxonomy and enum labels.
2. `GET /activities` is re-fetched whenever selection, filters or refresh token changes. Search input is debounced by 280 ms.
3. Drag/resize applies an optimistic local date change, sends `PATCH /activities/{id}`, replaces the row with the server response, and restores the previous row on failure.
4. Mutations refresh the bootstrap so hierarchy counts and company colours stay consistent.

### Gantt rendering decision

GADA uses a tailored React/SVG/CSS timeline instead of a third-party Gantt component. The required one-company-one-bar grouping, service labels inside bars, notes beneath bars, custom company colours and hierarchy filtering would all require custom templates in a library. See [`GANTT_LIBRARY_DECISION.md`](GANTT_LIBRARY_DECISION.md).

The renderer uses:

- UTC-normalised ISO dates to avoid timezone drift.
- CSS sticky positioning for row labels and the timeline header.
- Pointer events for move/resize, with per-day snapping.
- Company sort order from the directory for stable grouping.

## 4. Backend architecture

```text
app/
├── main.py                 app factory, CORS, security headers, error handlers
├── config.py               environment settings (pydantic-settings)
├── database.py             engine + session dependency
├── enums.py                review status, sync status, service groups, source kinds
├── schemas.py              Pydantic request/response contracts
├── api/
│   ├── router.py           composition
│   ├── health.py           readiness
│   ├── reference.py        bootstrap, tree, companies, service types, sources
│   ├── activities.py       activity CRUD + overrides
│   ├── integrations.py     incoming queue
│   └── deps.py             optional X-API-Key enforcement
├── models/                 SQLAlchemy models
├── services/               business logic
└── scripts/dev.py          embedded PostgreSQL + migrations + API
```

The API prefix is `/api/v1`. OpenAPI is available at `/docs`.

### Validation and consistency rules

- Country must belong to region; customer to country; rig to customer and country; project to rig and customer.
- An activity's service types must be offered by the selected service company.
- `end_date >= start_date` is enforced in the API and by a database check constraint.
- Manual activities cannot carry an external source ID; sourced activities require one.
- `(source_system_id, external_source_id)` is unique.
- A company with activity windows cannot be deleted; it must be deactivated instead.

### Error model

Service-level errors map to consistent HTTP responses:

| Status | Meaning |
| --- | --- |
| 404 | Referenced record not found |
| 409 | Duplicate source key, duplicate company, or company in use |
| 422 | Validation/business rule failure |
| 401 | Missing/invalid integration API key when configured |

## 5. Data model

### Hierarchy

- `regions` 1—N `countries`
- `countries` 1—N `customers`
- `customers` 1—N `rigs`
- `rigs` 1—N `projects`

Activity windows also store all five dimension IDs directly. This denormalisation keeps the analytical fact table queryable and allows historical dimensions reported by a source to remain intact.

### Company directory and taxonomy

- `service_companies` — name, code, bar/accent/text colours, active flag, sort order.
- `service_types` — code, name, group (`ML`, `MWD`, `LWD`, `DD`, `OTHERS`), sort order.
- `company_service_types` — many-to-many offering matrix.
- `activity_service_types` — many-to-many scope per activity.

### Activity window

Core fields: `gad_activity_id`, title, five hierarchy dimensions, service company, start/end date, GADA review status and notes.

Source fields: source system, external source ID, source status, confidence, URL, version, raw payload, observed time, last synced time, removed time, sync status, manual-verification flag.

`GAD-XXXXXXXXXX` identifiers (legacy prefix retained) are generated for new activities. Seed rows use readable `GAD-AU####` / `GAD-ADI#######` identifiers.

### Overrides

`activity_field_overrides` stores one row per `(activity_id, field_name)`:

- `source_value` — upstream evidence captured when the local edit was made.
- `override_value` — the locally verified value.
- `overridden_by`, `overridden_at`, `note`.

When a tracked field on a sourced activity changes, the API:

1. Captures the source value (from `source_payload` where available, otherwise the previous value).
2. Records or updates the override.
3. Sets `sync_status = OVERRIDDEN`.
4. Sets `is_manually_verified = true`.

A future sync worker must consult this table and refuse to overwrite an active override.

### Incoming queue

`source_systems` registers `MANUAL`, `ADI`, `EXTERNAL_API` and `EXCEL_IMPORT`. `incoming_activities` stores source key, event type (`UPSERT`/`REMOVED`), payload, source version/URL, timestamps, queue status, duplicate flags, applied/duplicate activity references and error text.

Duplicate detection checks whether the source key already maps to a GADA activity and marks the queue item accordingly; it never creates a second activity for the same key.

## 6. Security posture (Phase 1)

- CORS restricted to configured browser origins.
- `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy` response headers.
- Integration routes can require `X-API-Key`; credentials are environment values, never database fields.
- No user authentication or RBAC yet. The app is intended for a trusted local network until Phase 2 adds login and roles.

## 7. Deployment path

Local development can use Docker PostgreSQL or `pgserver`. A future shared deployment will:

1. Point `DATABASE_URL` at a managed PostgreSQL instance.
2. Run `alembic upgrade head`.
3. Serve FastAPI behind a reverse proxy with TLS.
4. Build the frontend and serve static assets.
5. Set `AUTO_SEED=false`, a strong `INTEGRATION_API_KEY`, and explicit `CORS_ORIGINS`.

## 8. Known Phase 1 limitations

- No authentication/RBAC, audit actor identity, or per-user permissions.
- No automated ADI polling or queue-apply worker.
- No real-time collaboration (users refresh to see others' changes).
- No advanced competitive-intelligence analytics.
- SQLite is used only by automated backend tests; runtime validation uses PostgreSQL.
