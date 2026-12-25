import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import type { Bootstrap, Company, CompanyPayload } from "../types";
import { api } from "../api";
import { Modal } from "./Modal";
import { AlertIcon, PlusIcon, TrashIcon } from "./icons";
import { PlaceholderTag } from "./PlaceholderTag";
import {
  isPlaceholderServiceCompany,
  isPlaceholderServiceType,
} from "../placeholders";

type ToastTone = "success" | "error" | "info";

interface CompanyManagerProps {
  open: boolean;
  bootstrap: Bootstrap;
  onClose: () => void;
  onChanged: () => void;
  onToast: (tone: ToastTone, message: string) => void;
}

interface CompanyForm {
  name: string;
  code: string;
  color: string;
  accentColor: string;
  textColor: string;
  serviceTypeIds: number[];
  isActive: boolean;
}

interface ColourPreset {
  label: string;
  color: string;
  accent: string;
  text: string;
}

const PRESETS: ColourPreset[] = [
  { label: "OFI black / gold", color: "#111827", accent: "#F2B705", text: "#FFFFFF" },
  { label: "SLB blue", color: "#1E5AA8", accent: "#7FB2F0", text: "#FFFFFF" },
  { label: "Halliburton red", color: "#C8102E", accent: "#FFB3BF", text: "#FFFFFF" },
  { label: "Geolog green", color: "#1F8A4C", accent: "#8FE3B0", text: "#FFFFFF" },
  { label: "Baker Hughes purple", color: "#6B3FA0", accent: "#C9A8F0", text: "#FFFFFF" },
  { label: "Teal", color: "#0F766E", accent: "#5EEAD4", text: "#FFFFFF" },
  { label: "Amber", color: "#B45309", accent: "#FCD34D", text: "#FFFFFF" },
  { label: "Slate", color: "#334155", accent: "#94A3B8", text: "#FFFFFF" },
];

function blankForm(): CompanyForm {
  return {
    name: "",
    code: "",
    color: "#334155",
    accentColor: "#94A3B8",
    textColor: "#FFFFFF",
    serviceTypeIds: [],
    isActive: true,
  };
}

function formFromCompany(company: Company): CompanyForm {
  return {
    name: company.name,
    code: company.code,
    color: company.color,
    accentColor: company.accent_color,
    textColor: company.text_color,
    serviceTypeIds: company.service_types.map((type) => type.id),
    isActive: company.is_active,
  };
}

function sortCompanies(list: Company[]): Company[] {
  return [...list].sort(
    (a, b) => a.sort_order - b.sort_order || a.name.localeCompare(b.name),
  );
}

function errorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Something went wrong. Please try again.";
}

export function CompanyManager({
  open,
  bootstrap,
  onClose,
  onChanged,
  onToast,
}: CompanyManagerProps) {
  const [companies, setCompanies] = useState<Company[]>([]);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<CompanyForm>(blankForm);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const wasOpen = useRef(false);

  useEffect(() => {
    if (!open) {
      wasOpen.current = false;
      return;
    }
    if (wasOpen.current) return;
    wasOpen.current = true;

    const list = sortCompanies(bootstrap.companies);
    setCompanies(list);
    setError(null);
    setSaving(false);
    setDeleting(false);
    const first = list[0] ?? null;
    if (first) {
      setEditingId(first.id);
      setForm(formFromCompany(first));
    } else {
      setEditingId(null);
      setForm(blankForm());
    }
  }, [open, bootstrap.companies]);

  const selectedCompany =
    editingId != null
      ? companies.find((company) => company.id === editingId) ?? null
      : null;
  const groupedTypes = bootstrap.service_groups
    .map((group) => ({
      group,
      types: bootstrap.service_types.filter(
        (type) => type.group === group.value,
      ),
    }))
    .filter((entry) => entry.types.length > 0);
  const selectedCodes = bootstrap.service_types
    .filter((type) => form.serviceTypeIds.includes(type.id))
    .map((type) => type.code)
    .join(" · ");

  function setField<K extends keyof CompanyForm>(
    key: K,
    value: CompanyForm[K],
  ): void {
    setForm((previous) => ({ ...previous, [key]: value }));
  }

  function selectCompany(company: Company): void {
    setEditingId(company.id);
    setForm(formFromCompany(company));
    setError(null);
  }

  function startNewCompany(): void {
    setEditingId(null);
    setForm(blankForm());
    setError(null);
  }

  function toggleServiceType(id: number): void {
    setForm((previous) => ({
      ...previous,
      serviceTypeIds: previous.serviceTypeIds.includes(id)
        ? previous.serviceTypeIds.filter((value) => value !== id)
        : [...previous.serviceTypeIds, id],
    }));
  }

  function applyPreset(preset: ColourPreset): void {
    setForm((previous) => ({
      ...previous,
      color: preset.color,
      accentColor: preset.accent,
      textColor: preset.text,
    }));
  }

  function validate(): string | null {
    if (!form.name.trim()) return "Company name is required.";
    if (form.serviceTypeIds.length === 0) {
      return "Select at least one service type the company provides.";
    }
    const colourPattern = /^#[0-9a-fA-F]{6}$/;
    if (
      !colourPattern.test(form.color) ||
      !colourPattern.test(form.accentColor) ||
      !colourPattern.test(form.textColor)
    ) {
      return "Colours must be six-digit hex values such as #1E5AA8.";
    }
    return null;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving || deleting) return;
    const message = validate();
    if (message) {
      setError(message);
      return;
    }

    const payload: CompanyPayload = {
      name: form.name.trim(),
      code: form.code.trim() ? form.code.trim().toUpperCase() : undefined,
      color: form.color.toUpperCase(),
      accent_color: form.accentColor.toUpperCase(),
      text_color: form.textColor.toUpperCase(),
      service_type_ids: form.serviceTypeIds,
      is_active: form.isActive,
    };

    setSaving(true);
    setError(null);
    try {
      if (editingId == null) {
        const saved = await api.createCompany(payload);
        setCompanies((previous) => sortCompanies([...previous, saved]));
        setEditingId(saved.id);
        setForm(formFromCompany(saved));
        onChanged();
        onToast("success", `Added ${saved.name} to the directory`);
      } else {
        const saved = await api.updateCompany(editingId, payload);
        setCompanies((previous) =>
          sortCompanies(
            previous.map((company) =>
              company.id === saved.id ? saved : company,
            ),
          ),
        );
        setForm(formFromCompany(saved));
        onChanged();
        onToast("success", `Updated ${saved.name}`);
      }
    } catch (submitError) {
      setError(errorText(submitError));
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!selectedCompany || saving || deleting) return;
    if (selectedCompany.activity_count > 0) {
      onToast(
        "info",
        `${selectedCompany.name} has activity windows. Deactivate it instead.`,
      );
      return;
    }
    const confirmed = window.confirm(
      `Delete ${selectedCompany.name} from the company directory?\n\n` +
        "This is only possible because it has no activity windows.",
    );
    if (!confirmed) return;

    setDeleting(true);
    setError(null);
    try {
      await api.deleteCompany(selectedCompany.id);
      const remaining = companies.filter(
        (company) => company.id !== selectedCompany.id,
      );
      setCompanies(remaining);
      const next = remaining[0] ?? null;
      if (next) {
        setEditingId(next.id);
        setForm(formFromCompany(next));
      } else {
        setEditingId(null);
        setForm(blankForm());
      }
      onChanged();
      onToast("success", `Deleted ${selectedCompany.name}`);
    } catch (deleteError) {
      setError(errorText(deleteError));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      wide
      eyebrow="Company directory"
      title="Service companies & colours"
      description="Configure one bar colour per company, the services it offers, and whether it remains active in filters."
      footer={
        <>
          {selectedCompany && (
            <button
              type="button"
              className="button button-danger modal-delete"
              onClick={handleDelete}
              disabled={
                saving || deleting || selectedCompany.activity_count > 0
              }
              title={
                selectedCompany.activity_count > 0
                  ? "Deactivate a company that already has activity windows."
                  : "Delete this company"
              }
            >
              <TrashIcon width={15} height={15} />
              {deleting ? "Deleting…" : "Delete company"}
            </button>
          )}
          <div className="modal-foot-actions">
            <button
              type="button"
              className="button button-subtle"
              onClick={onClose}
              disabled={saving || deleting}
            >
              Close
            </button>
            <button
              type="submit"
              form="company-form"
              className="button button-primary"
              disabled={saving || deleting}
            >
              {saving
                ? "Saving…"
                : editingId == null
                  ? "Add company"
                  : "Save company"}
            </button>
          </div>
        </>
      }
    >
      <div className="company-manager">
        <aside className="company-list-panel">
          <button
            type="button"
            className="button button-subtle company-add"
            onClick={startNewCompany}
          >
            <PlusIcon width={15} height={15} />
            Add company
          </button>
          <div className="company-list">
            {companies.map((company) => (
              <button
                key={company.id}
                type="button"
                className={`company-list-item ${
                  company.id === editingId ? "selected" : ""
                }`}
                onClick={() => selectCompany(company)}
              >
                <span
                  className="company-swatch"
                  style={{
                    background: company.color,
                    boxShadow: `inset 0 0 0 2px ${company.accent_color}`,
                  }}
                />
                <span className="company-list-copy">
                  <strong>{company.name}</strong>
                  <span>
                    {company.code} · {company.activity_count} activit
                    {company.activity_count === 1 ? "y" : "ies"}
                  </span>
                </span>
                {isPlaceholderServiceCompany(company) && <PlaceholderTag />}
                {!company.is_active && <span className="mini-tag">Inactive</span>}
              </button>
            ))}
            {companies.length === 0 && (
              <p className="field-hint">
                No companies yet. Add the first service company to start
                planning.
              </p>
            )}
          </div>
        </aside>

        <div className="company-editor">
          <div className="company-editor-head">
            <div
              className="company-editor-swatch"
              style={{
                background: form.color,
                boxShadow: `inset 0 0 0 3px ${form.accentColor}`,
              }}
            />
            <div>
              <span className="eyebrow">
                {editingId == null ? "New company" : `Company #${editingId}`}
              </span>
              <h3>
                {form.name.trim() || "Untitled company"}
                {selectedCompany && isPlaceholderServiceCompany(selectedCompany) && (
                  <PlaceholderTag />
                )}
              </h3>
              <p>
                {selectedCompany
                  ? `${selectedCompany.activity_count} activity window${
                      selectedCompany.activity_count === 1 ? "" : "s"
                    } currently grouped under this company.`
                  : "Not saved yet. Choose services and colours below."}
              </p>
            </div>
          </div>

          {error && (
            <div className="form-alert" role="alert">
              <AlertIcon width={17} height={17} />
              <span>{error}</span>
            </div>
          )}

          <form id="company-form" className="form" onSubmit={handleSubmit} noValidate>
            <div className="form-grid">
              <label className="field">
                <span>Company name</span>
                <input
                  type="text"
                  value={form.name}
                  maxLength={160}
                  placeholder="e.g. Weatherford"
                  onChange={(event) => setField("name", event.target.value)}
                />
              </label>
              <label className="field">
                <span>
                  Code <em>optional · generated if blank</em>
                </span>
                <input
                  type="text"
                  value={form.code}
                  maxLength={48}
                  placeholder="e.g. WFT"
                  onChange={(event) => setField("code", event.target.value)}
                />
              </label>
            </div>

            <section className="company-section">
              <div className="company-section-head">
                <h4>Bar colours</h4>
                <p>
                  The bar colour identifies the company; the accent is used for
                  the edge and directory highlight.
                </p>
              </div>
              <div className="color-grid">
                <label className="color-field">
                  <input
                    type="color"
                    value={form.color}
                    onChange={(event) => setField("color", event.target.value)}
                    aria-label="Bar colour"
                  />
                  <span>
                    Bar
                    <code>{form.color.toUpperCase()}</code>
                  </span>
                </label>
                <label className="color-field">
                  <input
                    type="color"
                    value={form.accentColor}
                    onChange={(event) =>
                      setField("accentColor", event.target.value)
                    }
                    aria-label="Accent colour"
                  />
                  <span>
                    Accent
                    <code>{form.accentColor.toUpperCase()}</code>
                  </span>
                </label>
                <label className="color-field">
                  <input
                    type="color"
                    value={form.textColor}
                    onChange={(event) =>
                      setField("textColor", event.target.value)
                    }
                    aria-label="Bar text colour"
                  />
                  <span>
                    Text
                    <code>{form.textColor.toUpperCase()}</code>
                  </span>
                </label>
              </div>

              <div className="preset-row">
                {PRESETS.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    className="colour-preset"
                    title={preset.label}
                    aria-label={`Apply ${preset.label}`}
                    onClick={() => applyPreset(preset)}
                  >
                    <span
                      className="colour-preset-swatch"
                      style={{
                        background: preset.color,
                        boxShadow: `inset 0 0 0 2px ${preset.accent}`,
                      }}
                    />
                    <span>{preset.label}</span>
                  </button>
                ))}
              </div>

              <div
                className="company-bar-preview"
                style={{
                  background: form.color,
                  color: form.textColor,
                  borderLeftColor: form.accentColor,
                }}
              >
                <span>{selectedCodes || "SERVICE CODES"}</span>
                <strong>{form.name.trim() || "Company preview"}</strong>
              </div>
            </section>

            <section className="company-section">
              <div className="company-section-head">
                <h4>Services offered</h4>
                <p>
                  Activities can only use service types listed here. Group ML,
                  MWD, LWD, DD and others within the one company bar.
                </p>
              </div>
              <div className="service-groups">
                {groupedTypes.map((entry) => (
                  <div className="service-group" key={entry.group.value}>
                    <span className="service-group-label">
                      {entry.group.label}
                    </span>
                    <div className="service-chip-grid">
                      {entry.types.map((type) => {
                        const selected = form.serviceTypeIds.includes(type.id);
                        return (
                          <button
                            key={type.id}
                            type="button"
                            className={`service-chip ${
                              selected ? "selected" : ""
                            }`}
                            aria-pressed={selected}
                            onClick={() => toggleServiceType(type.id)}
                          >
                            <span className="service-chip-code">{type.code}</span>
                            <span>{type.name}</span>
                            {isPlaceholderServiceType(type) && <PlaceholderTag />}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            </section>

            <label className="toggle-field">
              <input
                type="checkbox"
                checked={form.isActive}
                onChange={(event) =>
                  setField("isActive", event.target.checked)
                }
              />
              <span className="toggle-track" aria-hidden="true">
                <span />
              </span>
              <span className="toggle-copy">
                <strong>Active in company directory</strong>
                <em>
                  Inactive companies remain visible on existing bars but are
                  labelled in filters and selectors.
                </em>
              </span>
            </label>

            {selectedCompany && selectedCompany.activity_count > 0 && (
              <p className="company-danger-hint">
                This company has activity windows, so it cannot be deleted. Set
                it inactive if it has left the market.
              </p>
            )}
          </form>
        </div>
      </div>
    </Modal>
  );
}
