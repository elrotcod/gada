# GADA Production Operations Runbook

**Release:** GADA 1.0.0  
**Release date:** 2026-12-27  
**Baseline commit:** `7b48936` (release changes are local and uncommitted pending Founder authorization)  
**Database:** PostgreSQL 16 in Docker container `gad-postgres`, database `gad` on host port `5432`  
**Alembic head:** `7a1c2e9d4b30`  
**Operational data:** 24 activities = 14 SAMPLE + 2 ADI + 8 Founder-approved OFI activities (`OFI_PDF`, source version `OFI-GANTT-2026-12-23`). The 15 rows awaiting Founder decisions and R07 (ON HOLD) are **not** imported.

This runbook covers local official operation on the Founder's Windows workstation. GADA has no user login/RBAC and is not hardened for internet exposure; keep it on trusted local/network infrastructure.

## 1. Start GADA

Run from the repository root `D:\Kutya-Corp\Global-Aurvin-Drilling-Gantt`.

### 1.1 Start PostgreSQL

```powershell
docker compose up -d postgres
docker inspect --format "{{.State.Health.Status}}" gad-postgres
```

Wait until the output is `healthy`. The named Docker volume `global-aurvin-drilling-gantt_gad-postgres-data` holds the persistent database. **Never** run `docker compose down -v`, delete the volume, or run Docker prune commands that remove volumes.

### 1.2 Start the backend API

Terminal 1:

```powershell
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`alembic upgrade head` is a no-op when the database is current. Auto-seed runs on startup (`AUTO_SEED=true` by default) and is idempotent: it seeds only an empty database / missing master reference data and never overwrites user edits or imported activities.

### 1.3 Start the frontend

Terminal 2 (development server, current operational setup):

```powershell
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Optional built frontend (same API proxy, verified):

```powershell
cd frontend
npm run build
npm run preview -- --host 127.0.0.1 --port 4173 --strictPort
```

Use one frontend server at a time; both proxy `/api` to `http://127.0.0.1:8000`.

### 1.4 Verify startup

```powershell
Invoke-WebRequest -Uri http://127.0.0.1:8000/api/v1/health -UseBasicParsing
Invoke-WebRequest -Uri http://127.0.0.1:5173/ -UseBasicParsing
```

Expected health body: `{"status":"ok","database":"ok","version":"1.0.0",...}` with HTTP 200. If PostgreSQL is unreachable, `/api/v1/health` returns HTTP 503 with `"status":"degraded","database":"unavailable"`; the backend stays up and recovers automatically once PostgreSQL is available again (verified).

### 1.5 Local access URLs

- Application UI: <http://127.0.0.1:5173/>
- Backend root: <http://127.0.0.1:8000/>
- API documentation (OpenAPI): <http://127.0.0.1:8000/docs>
- Health/readiness: <http://127.0.0.1:8000/api/v1/health>

## 2. Stop and restart

- Stop backend/frontend: `Ctrl+C` in their terminals (or stop only the processes listening on ports 8000 / 5173).
- Restart PostgreSQL: `docker compose restart postgres` or `docker stop gad-postgres` then `docker start gad-postgres`.
- Restarting the backend, or stopping and starting PostgreSQL, preserves all operational data (verified by row-count and MD5 row digests before/after restart).

## 3. Configuration and secrets

- No `.env` is required for the current local setup. Defaults: `DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/gad`, `AUTO_SEED=true`, `ENVIRONMENT=development`.
- To override, copy `.env.example` to `.env` at the repository root (or `backend/.env`) and edit. `.env` is gitignored; never commit it. Real environment variables override `.env`.
- `INTEGRATION_API_KEY` (empty by default): when set, `/api/v1/integrations/*` requires the `X-API-Key` header. Set it before using integration routes.
- `CORS_ORIGINS` restricts browser origins allowed to call the API.
- The Docker Compose PostgreSQL port is published on all host interfaces (`5432:5432`) with development credentials (`postgres`/`postgres`). Restrict this port with the Windows firewall or change the password before allowing any untrusted machine to reach this host. To change it: update the PostgreSQL role password, update `DATABASE_URL` / `POSTGRES_PASSWORD`, and restart both database and backend.
- There is **no authentication or per-user authorization** in GADA 1.0.0. Keep both services bound to `127.0.0.1` (as above) or inside a trusted network. Do not expose them directly to the internet.

## 4. Backup

Backups are stored under the gitignored `backups/` directory. Keep copies on a second drive/location as well.

### Current verified backups

| Backup | Purpose | Size | SHA-256 |
| --- | --- | --- | --- |
| `backups/gad_backup_pre_ofi_import_20261227.dump` | Pre-OFI-import rollback checkpoint (16 activities: 14 SAMPLE + 2 ADI) | 75,873 bytes | `1AB4839F8BCF2090447496BE319DE1502FDD3D72757975485B854662815CD450` |
| `backups/gad_backup_production_release_20261227.dump` | Production release checkpoint (24 activities including 8 OFI) | 78,726 bytes | `C8499CB17C88019611DEBC26521C79FCC664B63618B86C7FFCD4188F1DA9AFCF` |

`backups/gad_backup_production_release_20261227.sha256` stores the release backup checksum.

### Create a new backup

```powershell
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
docker exec gad-postgres pg_dump -U postgres -d gad -Fc -Z 9 -f "/tmp/gad_backup_$stamp.dump"
docker cp "gad-postgres:/tmp/gad_backup_$stamp.dump" ".\backups\gad_backup_$stamp.dump"
docker exec gad-postgres pg_restore -l "/tmp/gad_backup_$stamp.dump" | Measure-Object -Line
docker exec gad-postgres rm -f "/tmp/gad_backup_$stamp.dump"
(Get-FileHash ".\backups\gad_backup_$stamp.dump" -Algorithm SHA256).Hash
```

Keep the printed checksum with the backup file. Do not use `pg_dump` on the Windows host (PostgreSQL client tools are not installed there); use `docker exec`.

## 5. Restore verification (isolated test database)

Always test a restore into a disposable `*_test` database first. Never point a test restore at `gad`.

```powershell
$dump = ".\backups\gad_backup_production_release_20261227.dump"
docker exec gad-postgres psql -U postgres -d postgres -c "DROP DATABASE IF EXISTS gad_restore_test;"
docker exec gad-postgres psql -U postgres -d postgres -c "CREATE DATABASE gad_restore_test;"
docker cp $dump gad-postgres:/tmp/restore_test.dump
docker exec gad-postgres pg_restore -U postgres -d gad_restore_test --no-owner --no-privileges --exit-on-error /tmp/restore_test.dump
docker exec gad-postgres psql -U postgres -d gad_restore_test -At -c "select 'activities=' || count(*) || ',ofi=' || count(*) filter (where source_system_id=6) from activity_windows; select 'alembic=' || version_num from alembic_version;"
docker exec gad-postgres psql -U postgres -d postgres -c "DROP DATABASE gad_restore_test;"
docker exec gad-postgres rm -f /tmp/restore_test.dump
```

Expected for the release backup: `pg_restore` exit code `0`, `activities=24,ofi=8`, `alembic=7a1c2e9d4b30`.

### Verified restore results (2026-12-27)

- Release backup restored into disposable `gad_restore_release_test`: exit code 0; all table row counts and row-content MD5 digests matched the live `gad` database exactly (24 activities, 8 OFI, all masters, Alembic head); test database dropped.
- Pre-OFI backup restored into disposable `gad_restore_preofi_test`: exit code 0; 16 activities, 0 OFI, 7 regions, 25 countries, 61 customers, 57 rigs, 30 rig owners, 7 projects, 10 companies, 11 service types, 5 source systems, Alembic head; test database dropped.
- Disposable restore databases were removed. The operational `gad` database was not modified by either restore test.

### Disaster recovery into the live database

The isolated restore procedure above is verified. A destructive overwrite of the live `gad` database was intentionally **not** performed during release acceptance. If recovery is ever required:

1. Stop the backend so no connections are active.
2. Create a safety backup of the current database (Section 4).
3. Restore the selected verified backup into `gad` with `pg_restore --clean --if-exists --no-owner --no-privileges --exit-on-error`, or drop/recreate `gad` and restore into it.
4. Run `..\.venv\Scripts\python.exe -m alembic upgrade head` from `backend/`.
5. Confirm counts/health, then restart the backend and frontend. Treat this as an emergency procedure and validate the restored data before resuming data entry.

## 6. Error recovery quick reference

| Symptom | Cause | Action |
| --- | --- | --- |
| Health returns HTTP 503 `database=unavailable` | PostgreSQL container stopped/unreachable | `docker compose up -d postgres` or `docker start gad-postgres`; wait for `healthy`. Backend recovers automatically. |
| Backend will not start, port 8000 error (`Errno 10048`) | Another backend is already listening on 8000 | Check `Get-NetTCPConnection -LocalPort 8000 -State Listen`; keep one backend only or stop the old process. |
| Frontend loads but API calls fail | Backend not running or wrong proxy target | Confirm `http://127.0.0.1:8000/api/v1/health` returns 200; confirm frontend is on 5173 or built preview on 4173. |
| 409 duplicate / overlap / relationship error in UI | Validation protected data (duplicate master name, same-rig overlap, relation in use) | Read the message; choose a distinct name/date/rig or resolve the linked records. Placeholder rig `UNASSIGNED` intentionally allows overlap. |
| PostgreSQL container missing | Docker Desktop stopped | Start Docker Desktop, then `docker compose up -d postgres`. Do not remove the volume. |

## 7. Release verification record (2026-12-27)

- Backend SQLite suite: **50 passed**.
- Backend PostgreSQL integration suite (`gad_test`, dropped after run): **85 passed**.
- Frontend: `npm run lint` **0 errors** (existing non-blocking style warnings only); `npm run build` **passed**; built preview proxy verified on 4173 then stopped.
- Playwright Chromium E2E (`gad_e2e_test`, dropped after run): **16 passed**, including the protected placeholder spec, four Gantt modes, master relationships, overlap/validation, activity lifecycle, and PDF/XLSX reporting.
- Live read-only acceptance: health 200 (`version 1.0.0`), bootstrap/masters/hierarchy, 24 activities (14 SAMPLE, 2 ADI, 8 OFI) unchanged, all four report groupings and PDF/XLSX exports returned HTTP 200 with valid signatures.
- Restart persistence: backend restart and PostgreSQL stop/start both preserved identical row counts and row-content MD5 digests for all operational tables. During the PostgreSQL stop, `/api/v1/health` returned 503 `degraded`; after start it recovered to 200 automatically.

## 8. Boundaries

- Local single-workstation operation; no cloud deployment, no multi-tenant isolation, no authentication/RBAC, no automated scheduled backups, and no off-host replication are implemented.
- 15 OFI source rows remain pending Founder decisions and R07 remains ON HOLD; do not import them until decided. Do not alter the 8 imported OFI activities' source payload or verification state unless through an approved operational decision.
- Do not modify ADI, `GADA.txt`, `imports/`, `output.txt`, or `frontend/e2e/zzz-placeholder.spec.ts`.
