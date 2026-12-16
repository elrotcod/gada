# ADI Integration Contract (Prepared, Not Connected)

GADA is designed to ingest ADI and other external sources without coupling to ADI's codebase. Phase 1 provides the contract, storage and duplicate detection. **No outbound ADI request is made and no sync worker is running.**

## 1. Identity

Every sourced activity has:

| Field | Purpose |
| --- | --- |
| `source_system_code` | Source registry key, e.g. `ADI` |
| `external_source_id` | Stable identifier in the source system |
| `gad_activity_id` | GADA-owned stable identifier (legacy field name retained) |
| `source_version` | Source revision/etag/version string |
| `source_status` | Source-owned status text, separate from GADA review status |
| `source_confidence` | Optional 0–1 confidence |
| `source_url` | Optional deep link |
| `source_observed_at` | When the source observed the data |
| `last_synced_at` | Last successful application |
| `source_removed_at` | When the source stopped reporting/removed it |
| `sync_status` | `MANUAL`, `SYNCED`, `PENDING_REVIEW`, `OVERRIDDEN`, `CONFLICT`, `STALE`, `ERROR` |

The database enforces a unique `(source_system_id, external_source_id)` pair. A source key maps to **at most one** GADA activity.

## 2. Inbound queue endpoint

```http
POST /api/v1/integrations/incoming
Content-Type: application/json
X-API-Key: <configured key, optional in local development>
```

Request body:

```json
{
  "source_system_code": "ADI",
  "external_source_id": "ADI-ACT-000123",
  "event_type": "UPSERT",
  "source_version": "2026.12.14-3",
  "source_url": "https://adi.example.com/activities/ADI-ACT-000123",
  "external_updated_at": "2026-12-14T06:30:00Z",
  "payload": {
    "title": "MWD + LWD — Patchawarra appraisal",
    "region_code": "OC",
    "country_code": "AU",
    "customer_code": "SAN",
    "rig_code": "NTP-1",
    "project_code": "CB26",
    "service_company_code": "OFI",
    "service_type_codes": ["MWD", "LWD"],
    "start_date": "2026-12-18",
    "end_date": "2027-01-09",
    "status": "Confirmed",
    "notes": "Source-observed scope"
  }
}
```

Response: `201 Created` with the queue item, including:

- `status: "PENDING"` (no worker applies it in Phase 1)
- `duplicate_detected`
- `duplicate_of_activity_id` when the source key already maps to a GADA activity

Identical pending events (same source key, payload and version) are idempotent and return the existing queue row.

Read the queue:

```http
GET /api/v1/integrations/incoming?status=PENDING
GET /api/v1/integrations/sources
```

When `INTEGRATION_API_KEY` is set, all `/integrations/*` routes require the header. Missing/invalid keys return `401`.

## 3. Payload expectations for a future worker

The queue stores the raw payload without forcing a schema on the source. A future apply worker should map:

| Source payload key | GADA target |
| --- | --- |
| `region_code` | `regions.code` |
| `country_code` | `countries.code` |
| `customer_code` | `customers.code` |
| `rig_code` | `rigs.code` |
| `project_code` | `projects.code` |
| `service_company_code` | `service_companies.code` |
| `service_type_codes` | `activity_service_types` via `service_types.code` |
| `start_date`, `end_date` | activity dates |
| `title`, `notes` | display fields |
| source `status` | `source_status` (never GADA `status`) |

If a referenced dimension is missing, the queue item should move to `ERROR` or a review state; it must not invent hierarchy records silently.

## 4. Conflict resolution policy

1. **Match by source key first.** Never create a second GADA activity for the same `(source, external id)`.
2. **Create once.** If the key is new and mapping succeeds, create a GADA activity with `sync_status = PENDING_REVIEW` (or `SYNCED` when the source explicitly confirms a successful sync).
3. **Respect overrides.** For each tracked field, check `activity_field_overrides`. If an override exists, keep the local value, retain the new source evidence, and leave `sync_status = OVERRIDDEN`.
4. **Apply non-overridden fields.** Update fields without overrides; set `last_synced_at`, `source_version`, `source_observed_at` and source metadata.
5. **Surface conflicts.** If a source value contradicts a locally verified value in a way the policy cannot resolve automatically, set `sync_status = CONFLICT` and require review. Do not silently overwrite.
6. **Removal never deletes.** A source `REMOVED` event or a source that stops reporting must set `source_removed_at` / `STALE` and preserve the GADA activity. GADA activities are deleted only by an explicit GADA user action.
7. **Idempotency.** Replayed events should be deduplicated by source key + version/payload before applying.

Tracked override fields currently include title, hierarchy dimensions, service company, dates, GADA review status, notes and service types.

## 5. Example queue write

```powershell
$body = @{
  source_system_code = "ADI"
  external_source_id = "ADI-ACT-000123"
  event_type = "UPSERT"
  source_version = "2026.12.14-3"
  payload = @{
    title = "MWD + LWD — Patchawarra appraisal"
    region_code = "OC"
    country_code = "AU"
    customer_code = "SAN"
    rig_code = "NTP-1"
    project_code = "CB26"
    service_company_code = "OFI"
    service_type_codes = @("MWD", "LWD")
    start_date = "2026-12-18"
    end_date = "2027-01-09"
    status = "Confirmed"
  }
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
  -Method Post `
  -Uri http://127.0.0.1:8000/api/v1/integrations/incoming `
  -ContentType application/json `
  -Body $body
```

## 6. Future worker outline

```text
loop:
  claim PENDING queue rows (row lock)
  resolve source + external key
  validate/mapping of dimensions and service types
  if duplicate key exists -> update candidate for that activity
  for each field:
    if active override -> preserve local, record source evidence
    else -> apply source value
  set sync_status (SYNCED / OVERRIDDEN / CONFLICT / ERROR)
  set applied_activity_id / processed_at / error_message
  commit
```

A worker should run as a separate process from the API, use the same PostgreSQL database, and log every decision. Phase 2 will add authentication and audit actor identity before automation is enabled.

## 7. Non-goals in Phase 1

- Outbound calls to ADI.
- Automatic queue application.
- Source credential storage in the database.
- Deletion propagation from ADI to GADA.
- Real-time push to browsers.
