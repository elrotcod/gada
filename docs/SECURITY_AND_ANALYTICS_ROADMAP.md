# Security, Deployment & Analytics Roadmap

Phase 1 is a working local MVP for a trusted environment. The following capabilities are **prepared for, but not implemented**, so they can be added without redesigning the activity or integration model.

## 1. Current controls

- PostgreSQL-backed shared data with transactional writes.
- CORS restricted by `CORS_ORIGINS`.
- Security response headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`.
- Optional `X-API-Key` protection for `/api/v1/integrations/*` via `INTEGRATION_API_KEY`.
- Source credentials are environment/secret values, never stored in the database.
- Company deletion is blocked while activity windows reference it; deactivation is the safe path.
- Source-key uniqueness and date-order constraints at the database level.
- Field-level overrides preserve manually verified values.
- Local database files and `.env` secrets are excluded by `.gitignore`.

## 2. Authentication & RBAC (Phase 2)

Planned model:

| Role | Capabilities |
| --- | --- |
| Viewer | Read hierarchy, activities, companies and notes |
| Planner | Create/edit activity windows and notes |
| Verifier | Confirm/propose/watchlist transitions; verify sourced fields |
| Admin | Company directory, source configuration, users and roles |

Implementation notes:

- Add `users`, `roles`, `user_roles` and session/token tables.
- Use short-lived access tokens plus refresh/session rotation; hash passwords with Argon2id.
- Enforce permissions in the API service layer, not only in the UI.
- Add `created_by` / `updated_by` / `verified_by` references to activities and overrides.
- Keep the integration API key for machine-to-machine calls, separate from user sessions.
- Add CSRF protection if cookie-based sessions are used.
- Add rate limiting and login throttling at the reverse proxy or API gateway.

## 3. Audit logging (Phase 2)

Current `overridden_by` defaults to `local-user`; this is a placeholder until identity exists.

Planned audit events:

- Activity created / updated / deleted (field-level before/after).
- GADA status transitions.
- Manual verification and override changes.
- Company colour/service/active changes.
- Queue events: received, duplicate detected, applied, skipped, error.
- Authentication and permission failures.

Store append-only audit rows with actor, timestamp, request/correlation ID, entity type, entity ID, action and JSON diff. Expose an admin audit view and retain logs according to the organisation's data policy.

## 4. ADI sync worker (Phase 2)

The queue contract and duplicate detection already exist. Next steps:

1. Build a separate worker process with a database row-claim strategy.
2. Add dimension/service mapping with explicit error handling.
3. Apply non-overridden fields only; preserve active overrides.
4. Set `source_removed_at` / `STALE` on removal; never delete GADA activities.
5. Add retry/backoff, dead-letter handling and operational metrics.
6. Record actor/worker identity and full decision logs.
7. Add an admin review screen for `PENDING_REVIEW` and `CONFLICT` items.

## 5. Advanced competitive intelligence (Phase 3)

Potential analytics, once the operational data is trusted:

- Company share of rig-days by region, country, customer and service group.
- Service-mix trends (ML/MWD/LWD/DD/Others) over time.
- Win/loss and proposal conversion by customer and company.
- Rig utilisation and activity-window overlap detection.
- Source-vs-GADA variance and override frequency by field/company.
- Forward-looking demand heatmaps by basin and quarter.
- Competitor positioning summaries with drill-through to source evidence.

Analytics should be read-only and built on stable activity IDs, explicit date ranges and documented aggregation rules. Avoid mixing GADA review status with source status in headline metrics.

## 6. Deployment & operations (Phase 2)

- Managed PostgreSQL with automated backups, PITR and connection pooling.
- FastAPI behind TLS reverse proxy; static frontend build served separately or via CDN.
- Separate secrets management for database, integration keys and future identity provider.
- Health/readiness probes, structured JSON logs, error tracking and uptime alerts.
- Migrations run as a release step, not on every API process start.
- `AUTO_SEED=false` outside local development.
- Least-privilege database roles for API, migrations and analytics.
- Regular restore drills and retention policy.

## 7. Data governance

- Document source ownership and permitted use for ADI/partner data.
- Define retention for raw source payloads and audit logs.
- Provide export/delete workflows for user-requested data handling.
- Record data-quality rules (required dimensions, valid service offerings, date sanity).
- Keep the "never auto-delete GADA activities" rule explicit in integration policy and tests.
