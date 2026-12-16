# Master data model

GADA keeps reusable reference records separate from activity windows. Activity
rows point at master records; they do not copy names, owners or locations into
themselves. This keeps the Gantt stable when a customer, rig or contractor is
corrected once.

## Directories

| Directory | Table | Key relationships |
| --- | --- | --- |
| Customers / operators | `customers` | `country_id → countries` |
| Rig owners / drilling contractors | `rig_owners` | optional `country_id → countries` |
| Drilling rigs | `rigs` | `country_id → countries`, optional `customer_id → customers`, optional `rig_owner_id → rig_owners` |
| Oilfield service companies | `service_companies` | many-to-many `service_types`, optional `hq_country_id` |
| Service types | `service_types` | grouped as `ML`, `MWD`, `LWD`, `DD`, `OTHERS` |
| Projects | `projects` | `rig_id → rigs`, `customer_id → customers` |
| Activities | `activity_windows` | `project_id`, `rig_id`, `customer_id`, primary `service_company_id` |

An activity also has an `activity_service_companies` association so one activity
can list multiple service companies. The legacy `service_company_id` column
remains the primary company for compatibility; every linked company gets its own
Gantt row for the same activity window.

### Ownership vocabulary

- **Customer / operator** — the company commissioning the drilling programme.
- **Rig owner** — the entity that owns the asset.
- **Drilling contractor** — the entity operating the rig for the customer. When
  the same company is both owner and contractor, `rig_owner_id` still records the
  owner and `contractor` records the operating name.
- A rig may have no recorded customer when the operator is undisclosed. The field
  is nullable on purpose; GADA leaves it blank rather than guessing.

## Verification fields

Customers, rig owners, rigs, service companies and service types carry:

| Field | Meaning |
| --- | --- |
| `website` | Company or asset landing page |
| `source_url` | The specific document/page supporting the record |
| `verification_status` | `VERIFIED`, `PARTIALLY_VERIFIED`, `UNVERIFIED` |
| `last_verified_at` | Date the source was last checked |
| `notes` | Caveats, conflicting evidence, undisclosed operators |

Status meanings:

- **VERIFIED** — an official source confirms the fields that are populated.
- **PARTIALLY_VERIFIED** — some fields are sourced, but at least one material
  field is missing or could not be confirmed.
- **UNVERIFIED** — quick-add or legacy sample data with no source URL. Never
  present this as confirmed master data.

`seed_master_data` only fills blank verification fields and only raises a status
from `UNVERIFIED`; it never downgrades or overwrites user edits.

## Duplicate prevention

`POST /api/v1/customers`, `/rig-owners`, `/rigs` and `/service-types`:

- reject a duplicate case-insensitive name with `409 Conflict`;
- reject a duplicate code;
- reject a rig name that already exists in the same country;
- validate foreign keys (`country_id`, `customer_id`, `rig_owner_id`) and reject
  a customer that does not belong to the rig's country.

The New Activity form uses the same endpoints for controlled quick-add. New
records default to `UNVERIFIED` unless a source URL is supplied.

## Australia seed coverage

The seed is deliberately Australia-first. It does not claim global coverage and
does not invent missing rigs, owners, customers or operational status.

### Rig owners (6)

| Owner | Status | Source |
| --- | --- | --- |
| Noble Corporation | VERIFIED | Noble fleet status report |
| Transocean | VERIFIED | Transocean fleet status report |
| Valaris (legacy fleet) | PARTIALLY_VERIFIED | Valaris/Legacy VAL fleet status report |
| Ensign Energy Services | PARTIALLY_VERIFIED | ensignenergy.com |
| Ventia (Easternwell) | VERIFIED | Ventia rig and well services page |
| Savanna Drilling (Total Energy Services) | PARTIALLY_VERIFIED | totalenergy.ca |

### Rigs (11)

Australia rig records with evidence:

| Rig | Owner | Status | Notes |
| --- | --- | --- | --- |
| Noble Deliverer | Noble | VERIFIED | Woodside contract, Q2 2027–Q1 2028 per Noble fleet status |
| Transocean Equinox | Transocean | VERIFIED | Future Santos contract; current operator undisclosed |
| Deepwater Skyros | Transocean | VERIFIED | Operator undisclosed; no customer assigned |
| Valaris MS-1 | Valaris (legacy) | VERIFIED | Fleet status records sale for recycling; `is_active` deliberately not changed without approval |
| Valaris 107 | Valaris (legacy) | PARTIALLY_VERIFIED | Legacy VAL fleet; Woodside/GB Energy/Emperor links retained only where sourced |

Existing sample rigs (Noble Tom Prosser, Noble Innovator, Ensign 970, Atlas
Predator 2, Weatherford 826, Noble Scott Marks) are retained and conservatively
annotated. Unknown fields stay blank.

Primary sources:

- Noble: <https://noblecorp.com/our-investors/reports-filings/fleet-status-report/>
- Transocean: <https://www.deepwater.com/investors/fleet-status-report>
- Valaris legacy fleet: <https://www.deepwater.com/documents/FleetStatusReport/2026/Legacy%20VAL/11022026-Fleet-Status-Report_FINAL.pdf>

### Customers / operators (12)

Santos, Beach Energy, INPEX Australia, Shell Australia, Cooper Energy and
Tamboran Resources are VERIFIED. Woodside Energy, Origin Energy, Chevron
Australia, Strike Energy, Empire Energy and Esso Australia are
PARTIALLY_VERIFIED because the operator/customer relation is sourced but the
company site itself blocked automated retrieval or did not confirm every field.

### Service companies (10)

OFI, SLB, Halliburton, Geolog, Baker Hughes, Weatherford, NOV, Expro,
TechnipFMC and Saipem. OFI remains UNVERIFIED (no public source URL recorded);
Weatherford is PARTIALLY_VERIFIED because its site blocked automated retrieval;
the remaining eight are VERIFIED against their official sites.

### Service types (11)

The taxonomy adds `SUBSEA`, `COMPLETIONS` and `EQUIPMENT` under `OTHERS` on top
of the original ML/MWD/LWD/DD entries. Company offerings remain editable in the
company directory and drive the service chips shown in the activity form.

## Remaining work

- New Zealand master records, then global coverage, using the same verification
  rules and source discipline.
- Editing endpoints for customers, rig owners and rigs (creation and duplicate
  prevention are implemented; update/archive endpoints are not).
- A bulk import path with the same duplicate and verification safeguards.
