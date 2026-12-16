import { useMemo, useState } from "react";
import type { KeyboardEvent } from "react";
import type { Bootstrap, Company, Customer, Rig } from "../types";
import { api } from "../api";
import { AlertIcon, CloseIcon } from "./icons";

export type QuickAddKind = "customer" | "rig" | "company";

interface MasterQuickAddProps {
  kind: QuickAddKind;
  bootstrap: Bootstrap;
  countryId: number | null;
  customerId: number | null;
  onCancel: () => void;
  onCreated: (record: Customer | Rig | Company) => void;
  onToast: (tone: "success" | "error" | "info", message: string) => void;
}

const COMPANY_PALETTE = [
  { color: "#0E7490", accent: "#67E8F9" },
  { color: "#6D28D9", accent: "#C4B5FD" },
  { color: "#BE123C", accent: "#FDA4AF" },
  { color: "#15803D", accent: "#86EFAC" },
  { color: "#B45309", accent: "#FCD34D" },
  { color: "#1D4ED8", accent: "#93C5FD" },
  { color: "#7C2D12", accent: "#FDBA74" },
  { color: "#3F3F46", accent: "#D4D4D8" },
];

const TITLES: Record<QuickAddKind, string> = {
  customer: "Add customer / operator",
  rig: "Add drilling rig",
  company: "Add service company",
};

function errorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Could not save the record. Please try again.";
}

/**
 * Controlled quick-add. Every record is created with UNVERIFIED evidence unless
 * a source URL is supplied, and the backend rejects duplicate names so a
 * typo cannot silently fork the master directory.
 */
export function MasterQuickAdd({
  kind,
  bootstrap,
  countryId,
  customerId,
  onCancel,
  onCreated,
  onToast,
}: MasterQuickAddProps) {
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [website, setWebsite] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [rigType, setRigType] = useState("");
  const [location, setLocation] = useState("");
  const [ownerId, setOwnerId] = useState<number | null>(null);
  const [serviceTypeIds, setServiceTypeIds] = useState<number[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const country = bootstrap.countries.find((item) => item.id === countryId);
  const customer = bootstrap.customers.find((item) => item.id === customerId);
  const palette =
    COMPANY_PALETTE[bootstrap.companies.length % COMPANY_PALETTE.length];

  const serviceGroups = useMemo(
    () =>
      bootstrap.service_groups
        .map((group) => ({
          group,
          types: bootstrap.service_types.filter(
            (type) => type.group === group.value,
          ),
        }))
        .filter((entry) => entry.types.length > 0),
    [bootstrap.service_groups, bootstrap.service_types],
  );

  function toggleServiceType(id: number) {
    setServiceTypeIds((previous) =>
      previous.includes(id)
        ? previous.filter((value) => value !== id)
        : [...previous, id],
    );
  }

  async function handleSubmit(): Promise<void> {
    if (saving) return;
    if (!name.trim()) {
      setError("Name is required.");
      return;
    }
    if (kind !== "company" && countryId == null) {
      setError("Select a country before adding this record.");
      return;
    }
    if (kind === "company" && serviceTypeIds.length === 0) {
      setError("Select at least one service type the company provides.");
      return;
    }

    setSaving(true);
    setError(null);
    try {
      if (kind === "customer") {
        const created = await api.createCustomer({
          name: name.trim(),
          code: code.trim() || null,
          country_id: countryId as number,
          website: website.trim() || null,
          source_url: sourceUrl.trim() || null,
          verification_status: "UNVERIFIED",
        });
        onCreated(created);
        onToast("success", `Added ${created.name} as an UNVERIFIED customer`);
      } else if (kind === "rig") {
        const owner =
          bootstrap.rig_owners.find((item) => item.id === ownerId) ?? null;
        const created = await api.createRig({
          name: name.trim(),
          code: code.trim() || null,
          country_id: countryId as number,
          customer_id: customerId,
          rig_owner_id: ownerId,
          contractor: owner?.name ?? null,
          rig_type: rigType.trim() || null,
          location: location.trim() || null,
          website: website.trim() || null,
          source_url: sourceUrl.trim() || null,
          verification_status: "UNVERIFIED",
        });
        onCreated(created);
        onToast("success", `Added ${created.name} as an UNVERIFIED rig`);
      } else {
        const created = await api.createCompany({
          name: name.trim(),
          code: code.trim() || undefined,
          color: palette.color,
          accent_color: palette.accent,
          text_color: "#FFFFFF",
          service_type_ids: serviceTypeIds,
          is_active: true,
        });
        onCreated(created);
        onToast("success", `Added ${created.name} as an UNVERIFIED company`);
      }
    } catch (submitError) {
      setError(errorText(submitError));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="quick-add-card" role="group" aria-label={TITLES[kind]}>
      <div className="quick-add-head">
        <div>
          <strong>{TITLES[kind]}</strong>
          <span>
            {kind === "company"
              ? "Created in the company directory as UNVERIFIED."
              : `Country: ${country?.name ?? "not selected"}${
                  kind === "rig"
                    ? ` · Customer: ${customer?.name ?? "unassigned"}`
                    : ""
                }`}
          </span>
        </div>
        <button
          type="button"
          className="quick-add-close"
          aria-label="Cancel quick add"
          onClick={onCancel}
        >
          <CloseIcon width={13} height={13} />
        </button>
      </div>

      {error && (
        <div className="form-alert" role="alert">
          <AlertIcon width={16} height={16} />
          <span>{error}</span>
        </div>
      )}

      <div className="quick-add-form">
        <label className="field field-span-2">
          <span>Name</span>
          <input
            type="text"
            value={name}
            maxLength={160}
            autoFocus
            placeholder={
              kind === "rig"
                ? "e.g. Noble Deliverer"
                : kind === "customer"
                  ? "e.g. Woodside Energy"
                  : "e.g. Weatherford"
            }
            onChange={(event) => setName(event.target.value)}
            onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
              if (event.key === "Enter") {
                event.preventDefault();
                void handleSubmit();
              }
            }}
          />
        </label>
        <label className="field">
          <span>
            Code <em>optional</em>
          </span>
          <input
            type="text"
            value={code}
            maxLength={48}
            placeholder="Auto-generated if blank"
            onChange={(event) => setCode(event.target.value)}
          />
        </label>
        <label className="field">
          <span>
            Website <em>optional</em>
          </span>
          <input
            type="url"
            value={website}
            maxLength={500}
            placeholder="https://…"
            onChange={(event) => setWebsite(event.target.value)}
          />
        </label>

        {kind === "rig" && (
          <>
            <label className="field">
              <span>Rig owner / contractor</span>
              <select
                value={ownerId ?? ""}
                onChange={(event) =>
                  setOwnerId(
                    event.target.value ? Number(event.target.value) : null,
                  )
                }
              >
                <option value="">Unknown / not recorded</option>
                {bootstrap.rig_owners.map((owner) => (
                  <option key={owner.id} value={owner.id}>
                    {owner.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Rig type</span>
              <input
                type="text"
                value={rigType}
                maxLength={80}
                placeholder="e.g. Jack-up, Land, Drillship"
                onChange={(event) => setRigType(event.target.value)}
              />
            </label>
            <label className="field field-span-2">
              <span>Location</span>
              <input
                type="text"
                value={location}
                maxLength={200}
                placeholder="e.g. Offshore Western Australia"
                onChange={(event) => setLocation(event.target.value)}
              />
            </label>
          </>
        )}

        {kind !== "company" && (
          <label className="field field-span-2">
            <span>
              Source URL <em>optional · required to claim VERIFIED</em>
            </span>
            <input
              type="url"
              value={sourceUrl}
              maxLength={1000}
              placeholder="https://…"
              onChange={(event) => setSourceUrl(event.target.value)}
            />
          </label>
        )}

        {kind === "company" && (
          <div className="service-groups field-span-2">
            {serviceGroups.map((entry) => (
              <div className="service-group" key={entry.group.value}>
                <span className="service-group-label">{entry.group.label}</span>
                <div className="service-chip-grid">
                  {entry.types.map((type) => {
                    const selected = serviceTypeIds.includes(type.id);
                    return (
                      <button
                        key={type.id}
                        type="button"
                        className={`service-chip ${selected ? "selected" : ""}`}
                        aria-pressed={selected}
                        onClick={() => toggleServiceType(type.id)}
                      >
                        <span className="service-chip-code">{type.code}</span>
                        <span>{type.name}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="quick-add-actions field-span-2">
          <button
            type="button"
            className="button button-subtle"
            onClick={onCancel}
            disabled={saving}
          >
            Cancel
          </button>
          <button
            type="button"
            className="button button-primary"
            disabled={saving}
            onClick={() => void handleSubmit()}
          >
            {saving ? "Saving…" : "Add record"}
          </button>
        </div>
      </div>
    </div>
  );
}
