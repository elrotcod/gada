import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import type {
  Activity,
  ActivityPayload,
  ActivityStatus,
  Bootstrap,
  Override,
  Selection,
} from "../types";
import { api } from "../api";
import {
  addDays,
  daysBetweenInclusive,
  formatDate,
  toISODate,
  todayUTC,
} from "../date";
import { Modal } from "./Modal";
import { AlertIcon, TrashIcon } from "./icons";

type ToastTone = "success" | "error" | "info";

interface ActivityModalProps {
  open: boolean;
  activity: Activity | null;
  bootstrap: Bootstrap;
  selection: Selection;
  onClose: () => void;
  onSaved: (activity: Activity, mode: "create" | "edit") => void;
  onDeleted: (activity: Activity) => void;
  onToast: (tone: ToastTone, message: string) => void;
}

interface Hierarchy {
  regionId: number | null;
  countryId: number | null;
  customerId: number | null;
  rigId: number | null;
  projectId: number | null;
}

interface FormState extends Hierarchy {
  title: string;
  companyId: number | null;
  serviceTypeIds: number[];
  startDate: string;
  endDate: string;
  status: ActivityStatus;
  notes: string;
  sourceCode: string;
  externalId: string;
  sourceStatus: string;
  confidence: string;
  sourceUrl: string;
  sourceVersion: string;
}

function projectForRig(bootstrap: Bootstrap, rigId: number) {
  return bootstrap.projects.find((project) => project.rig_id === rigId) ?? null;
}

function customerHasChain(bootstrap: Bootstrap, customerId: number): boolean {
  return bootstrap.rigs.some(
    (rig) =>
      rig.customer_id === customerId && projectForRig(bootstrap, rig.id) != null,
  );
}

function countryHasChain(bootstrap: Bootstrap, countryId: number): boolean {
  return bootstrap.customers.some(
    (customer) =>
      customer.country_id === countryId &&
      customerHasChain(bootstrap, customer.id),
  );
}

function pickCountry(bootstrap: Bootstrap, regionId: number) {
  const options = bootstrap.countries.filter(
    (country) => country.region_id === regionId,
  );
  return (
    options.find((country) => countryHasChain(bootstrap, country.id)) ??
    options[0] ??
    null
  );
}

function pickCustomer(bootstrap: Bootstrap, countryId: number) {
  const options = bootstrap.customers.filter(
    (customer) => customer.country_id === countryId,
  );
  return (
    options.find((customer) => customerHasChain(bootstrap, customer.id)) ??
    options[0] ??
    null
  );
}

function pickRig(bootstrap: Bootstrap, customerId: number) {
  const options = bootstrap.rigs.filter(
    (rig) => rig.customer_id === customerId,
  );
  return (
    options.find((rig) => projectForRig(bootstrap, rig.id) != null) ??
    options[0] ??
    null
  );
}

function defaultHierarchy(bootstrap: Bootstrap): Hierarchy {
  const region =
    bootstrap.regions.find((item) => item.code === "OC") ??
    bootstrap.regions.find((item) =>
      bootstrap.countries.some(
        (country) =>
          country.region_id === item.id && countryHasChain(bootstrap, country.id),
      ),
    ) ??
    bootstrap.regions[0] ??
    null;
  const country = region
    ? (bootstrap.countries.find(
        (item) => item.region_id === region.id && item.code === "AU",
      ) ?? pickCountry(bootstrap, region.id))
    : null;
  const customer = country ? pickCustomer(bootstrap, country.id) : null;
  const rig = customer ? pickRig(bootstrap, customer.id) : null;
  const project = rig ? projectForRig(bootstrap, rig.id) : null;
  return {
    regionId: region?.id ?? null,
    countryId: country?.id ?? null,
    customerId: customer?.id ?? null,
    rigId: rig?.id ?? null,
    projectId: project?.id ?? null,
  };
}

function hierarchyFromSelection(
  bootstrap: Bootstrap,
  selection: Selection,
): Hierarchy {
  const fallback = defaultHierarchy(bootstrap);
  if (selection.level === "all" || selection.id == null) return fallback;

  let regionId = fallback.regionId;
  let countryId = fallback.countryId;
  let customerId = fallback.customerId;
  let rigId = fallback.rigId;
  let projectId = fallback.projectId;

  if (selection.level === "region") {
    regionId = selection.id;
    const country = pickCountry(bootstrap, regionId);
    countryId = country?.id ?? null;
    const customer = country ? pickCustomer(bootstrap, country.id) : null;
    customerId = customer?.id ?? null;
    const rig = customer ? pickRig(bootstrap, customer.id) : null;
    rigId = rig?.id ?? null;
    projectId = rig ? projectForRig(bootstrap, rig.id)?.id ?? null : null;
  } else if (selection.level === "country") {
    const country = bootstrap.countries.find((item) => item.id === selection.id);
    if (country) {
      regionId = country.region_id;
      countryId = country.id;
      const customer = pickCustomer(bootstrap, country.id);
      customerId = customer?.id ?? null;
      const rig = customer ? pickRig(bootstrap, customer.id) : null;
      rigId = rig?.id ?? null;
      projectId = rig ? projectForRig(bootstrap, rig.id)?.id ?? null : null;
    }
  } else if (selection.level === "customer") {
    const customer = bootstrap.customers.find(
      (item) => item.id === selection.id,
    );
    if (customer) {
      const country = bootstrap.countries.find(
        (item) => item.id === customer.country_id,
      );
      countryId = country?.id ?? null;
      regionId = country?.region_id ?? null;
      customerId = customer.id;
      const rig = pickRig(bootstrap, customer.id);
      rigId = rig?.id ?? null;
      projectId = rig ? projectForRig(bootstrap, rig.id)?.id ?? null : null;
    }
  } else if (selection.level === "rig") {
    const rig = bootstrap.rigs.find((item) => item.id === selection.id);
    if (rig) {
      const customer = bootstrap.customers.find(
        (item) => item.id === rig.customer_id,
      );
      const country = bootstrap.countries.find(
        (item) => item.id === rig.country_id,
      );
      customerId = customer?.id ?? null;
      countryId = country?.id ?? null;
      regionId = country?.region_id ?? null;
      rigId = rig.id;
      projectId = projectForRig(bootstrap, rig.id)?.id ?? null;
    }
  } else {
    const project = bootstrap.projects.find(
      (item) => item.id === selection.id,
    );
    if (project) {
      const rig = bootstrap.rigs.find((item) => item.id === project.rig_id);
      const customer = bootstrap.customers.find(
        (item) => item.id === project.customer_id,
      );
      const country = bootstrap.countries.find(
        (item) => item.id === customer?.country_id,
      );
      projectId = project.id;
      rigId = rig?.id ?? null;
      customerId = customer?.id ?? null;
      countryId = country?.id ?? null;
      regionId = country?.region_id ?? null;
    }
  }

  return { regionId, countryId, customerId, rigId, projectId };
}

function buildCreateForm(
  bootstrap: Bootstrap,
  selection: Selection,
): FormState {
  const hierarchy = hierarchyFromSelection(bootstrap, selection);
  const company =
    bootstrap.companies.find((item) => item.code === "OFI") ??
    bootstrap.companies[0] ??
    null;
  const start = todayUTC();
  return {
    ...hierarchy,
    title: "",
    companyId: company?.id ?? null,
    serviceTypeIds:
      company && company.service_types.length > 0
        ? [company.service_types[0].id]
        : [],
    startDate: toISODate(start),
    endDate: toISODate(addDays(start, 13)),
    status: "PLANNED",
    notes: "",
    sourceCode: "MANUAL",
    externalId: "",
    sourceStatus: "",
    confidence: "",
    sourceUrl: "",
    sourceVersion: "",
  };
}

function buildEditForm(activity: Activity): FormState {
  return {
    regionId: activity.region_id,
    countryId: activity.country_id,
    customerId: activity.customer_id,
    rigId: activity.rig_id,
    projectId: activity.project_id,
    title: activity.title,
    companyId: activity.service_company_id,
    serviceTypeIds: activity.service_types.map((type) => type.id),
    startDate: activity.start_date,
    endDate: activity.end_date,
    status: activity.status,
    notes: activity.notes ?? "",
    sourceCode: activity.source_system.code,
    externalId: activity.external_source_id ?? "",
    sourceStatus: activity.source_status ?? "",
    confidence:
      activity.source_confidence == null
        ? ""
        : String(activity.source_confidence),
    sourceUrl: activity.source_url ?? "",
    sourceVersion: activity.source_version ?? "",
  };
}

function errorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Something went wrong. Please try again.";
}

function formatDateTime(value: string | null): string {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString("en-AU", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function displayValue(value: unknown): string {
  if (value == null || value === "") return "—";
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.join(", ");
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function ActivityModal({
  open,
  activity,
  bootstrap,
  selection,
  onClose,
  onSaved,
  onDeleted,
  onToast,
}: ActivityModalProps) {
  const [form, setForm] = useState<FormState>(() =>
    buildCreateForm(bootstrap, selection),
  );
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [overrides, setOverrides] = useState<Override[]>([]);
  const [loadingOverrides, setLoadingOverrides] = useState(false);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setSaving(false);
    setDeleting(false);
    setOverrides([]);
    setForm(
      activity
        ? buildEditForm(activity)
        : buildCreateForm(bootstrap, selection),
    );

    if (activity && activity.source_system.code !== "MANUAL") {
      let alive = true;
      setLoadingOverrides(true);
      api
        .overrides(activity.id)
        .then((rows) => {
          if (alive) setOverrides(rows);
        })
        .catch(() => {
          // Overrides are supplemental; the activity still loads without them.
        })
        .finally(() => {
          if (alive) setLoadingOverrides(false);
        });
      return () => {
        alive = false;
      };
    }
    setLoadingOverrides(false);
    return undefined;
  }, [open, activity, bootstrap, selection]);

  const countries = useMemo(
    () =>
      bootstrap.countries.filter(
        (country) => country.region_id === form.regionId,
      ),
    [bootstrap.countries, form.regionId],
  );
  const customers = useMemo(
    () =>
      bootstrap.customers.filter(
        (customer) => customer.country_id === form.countryId,
      ),
    [bootstrap.customers, form.countryId],
  );
  const rigs = useMemo(
    () =>
      bootstrap.rigs.filter(
        (rig) =>
          rig.customer_id === form.customerId &&
          rig.country_id === form.countryId,
      ),
    [bootstrap.rigs, form.customerId, form.countryId],
  );
  const projects = useMemo(
    () => bootstrap.projects.filter((project) => project.rig_id === form.rigId),
    [bootstrap.projects, form.rigId],
  );
  const selectedCompany =
    bootstrap.companies.find((company) => company.id === form.companyId) ??
    null;
  const offeredTypes = selectedCompany?.service_types ?? [];
  const groupedTypes = bootstrap.service_groups
    .map((group) => ({
      group,
      types: offeredTypes.filter((type) => type.group === group.value),
    }))
    .filter((entry) => entry.types.length > 0);
  const syncLabel =
    bootstrap.sync_statuses.find(
      (status) => status.value === activity?.sync_status,
    )?.label ?? activity?.sync_status;
  const isSourced = form.sourceCode !== "MANUAL";
  const dateSummary =
    form.startDate &&
    form.endDate &&
    form.endDate >= form.startDate &&
    !Number.isNaN(new Date(form.startDate).getTime())
      ? `${formatDate(form.startDate)} → ${formatDate(form.endDate)} · ${daysBetweenInclusive(
          form.startDate,
          form.endDate,
        )} days`
      : null;

  function setField<K extends keyof FormState>(
    key: K,
    value: FormState[K],
  ): void {
    setForm((previous) => ({ ...previous, [key]: value }));
  }

  function changeRegion(regionId: number | null): void {
    const country =
      regionId != null ? pickCountry(bootstrap, regionId) : null;
    const customer = country ? pickCustomer(bootstrap, country.id) : null;
    const rig = customer ? pickRig(bootstrap, customer.id) : null;
    const project = rig ? projectForRig(bootstrap, rig.id) : null;
    setForm((previous) => ({
      ...previous,
      regionId,
      countryId: country?.id ?? null,
      customerId: customer?.id ?? null,
      rigId: rig?.id ?? null,
      projectId: project?.id ?? null,
    }));
  }

  function changeCountry(countryId: number | null): void {
    const customer =
      countryId != null ? pickCustomer(bootstrap, countryId) : null;
    const rig = customer ? pickRig(bootstrap, customer.id) : null;
    const project = rig ? projectForRig(bootstrap, rig.id) : null;
    setForm((previous) => ({
      ...previous,
      countryId,
      customerId: customer?.id ?? null,
      rigId: rig?.id ?? null,
      projectId: project?.id ?? null,
    }));
  }

  function changeCustomer(customerId: number | null): void {
    const rig = customerId != null ? pickRig(bootstrap, customerId) : null;
    const project = rig ? projectForRig(bootstrap, rig.id) : null;
    setForm((previous) => ({
      ...previous,
      customerId,
      rigId: rig?.id ?? null,
      projectId: project?.id ?? null,
    }));
  }

  function changeRig(rigId: number | null): void {
    const project = rigId != null ? projectForRig(bootstrap, rigId) : null;
    setForm((previous) => ({
      ...previous,
      rigId,
      projectId: project?.id ?? null,
    }));
  }

  function changeCompany(companyId: number | null): void {
    const company =
      bootstrap.companies.find((item) => item.id === companyId) ?? null;
    const offered = company?.service_types.map((type) => type.id) ?? [];
    setForm((previous) => {
      const kept = previous.serviceTypeIds.filter((id) => offered.includes(id));
      return {
        ...previous,
        companyId,
        serviceTypeIds:
          kept.length > 0 ? kept : offered.length > 0 ? [offered[0]] : [],
      };
    });
  }

  function toggleServiceType(id: number): void {
    setForm((previous) => ({
      ...previous,
      serviceTypeIds: previous.serviceTypeIds.includes(id)
        ? previous.serviceTypeIds.filter((value) => value !== id)
        : [...previous.serviceTypeIds, id],
    }));
  }

  function validate(): string | null {
    if (
      form.regionId == null ||
      form.countryId == null ||
      form.customerId == null ||
      form.rigId == null ||
      form.projectId == null
    ) {
      return "Complete the region, country, customer, rig and project selection.";
    }
    if (form.companyId == null) return "Select a service company.";
    if (form.serviceTypeIds.length === 0) {
      return "Select at least one service type for the company.";
    }
    if (!form.startDate || !form.endDate) {
      return "Both start and end dates are required.";
    }
    if (form.endDate < form.startDate) {
      return "End date must be on or after the start date.";
    }
    if (activity && !form.title.trim()) {
      return "Title cannot be empty. It may be auto-generated when created.";
    }
    if (isSourced && !form.externalId.trim()) {
      return "External Source ID is required for sourced activities.";
    }
    if (form.confidence.trim()) {
      const value = Number(form.confidence);
      if (!Number.isFinite(value) || value < 0 || value > 1) {
        return "Source confidence must be a number between 0 and 1.";
      }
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

    const confidence =
      isSourced && form.confidence.trim() !== ""
        ? Number(form.confidence)
        : null;
    const payload: ActivityPayload = {
      title: form.title.trim() || (activity ? form.title.trim() : null),
      region_id: form.regionId as number,
      country_id: form.countryId as number,
      customer_id: form.customerId as number,
      rig_id: form.rigId as number,
      project_id: form.projectId as number,
      service_company_id: form.companyId as number,
      service_type_ids: form.serviceTypeIds,
      start_date: form.startDate,
      end_date: form.endDate,
      status: form.status,
      notes: form.notes.trim() || null,
      source_system_code: form.sourceCode,
      external_source_id: isSourced ? form.externalId.trim() : null,
      source_status: isSourced ? form.sourceStatus.trim() || null : null,
      source_confidence: confidence,
      source_url: isSourced ? form.sourceUrl.trim() || null : null,
      source_version: isSourced ? form.sourceVersion.trim() || null : null,
    };

    setSaving(true);
    setError(null);
    try {
      if (activity) {
        const saved = await api.updateActivity(activity.id, payload);
        onSaved(saved, "edit");
        onToast("success", `Saved ${saved.gad_activity_id}`);
      } else {
        const saved = await api.createActivity(payload);
        onSaved(saved, "create");
        onToast("success", `Created ${saved.gad_activity_id}`);
      }
    } catch (submitError) {
      setError(errorText(submitError));
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!activity || deleting || saving) return;
    const confirmed = window.confirm(
      `Delete ${activity.gad_activity_id} — “${activity.title}” from GADA?\n\n` +
        "This removes the activity window from the shared plan. " +
        "It never deletes data from the source system.",
    );
    if (!confirmed) return;

    setDeleting(true);
    setError(null);
    try {
      await api.deleteActivity(activity.id);
      onDeleted(activity);
      onToast("success", `Deleted ${activity.gad_activity_id}`);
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
      eyebrow={activity ? "Activity window" : "New activity window"}
      title={activity ? activity.title : "Add to the operational plan"}
      description={
        activity
          ? `${activity.gad_activity_id} · ${activity.service_company.name}`
          : "One service company produces one GADA bar, scoped by the services it provides."
      }
      footer={
        <>
          {activity && (
            <button
              type="button"
              className="button button-danger modal-delete"
              onClick={handleDelete}
              disabled={saving || deleting}
            >
              <TrashIcon width={15} height={15} />
              {deleting ? "Deleting…" : "Delete activity"}
            </button>
          )}
          <div className="modal-foot-actions">
            <button
              type="button"
              className="button button-subtle"
              onClick={onClose}
              disabled={saving || deleting}
            >
              Cancel
            </button>
            <button
              type="submit"
              form="activity-form"
              className="button button-primary"
              disabled={saving || deleting}
            >
              {saving
                ? "Saving…"
                : activity
                  ? "Save changes"
                  : "Create activity"}
            </button>
          </div>
        </>
      }
    >
      <form
        id="activity-form"
        className="form"
        onSubmit={handleSubmit}
        noValidate
      >
        <div className="form-summary">
          <span className="form-summary-id">
            {activity ? activity.gad_activity_id : "GADA activity · new"}
          </span>
          <span>{dateSummary ?? "Choose a start and end date"}</span>
          {activity && (
            <span
              className={`sync-pill sync-${activity.sync_status.toLowerCase()}`}
            >
              {syncLabel}
            </span>
          )}
        </div>

        {error && (
          <div className="form-alert" role="alert">
            <AlertIcon width={17} height={17} />
            <span>{error}</span>
          </div>
        )}

        <section className="form-section">
          <div className="form-section-head">
            <span className="section-index">01</span>
            <div>
              <h3>Window details</h3>
              <p>Review status is GADA-owned and independent of source status.</p>
            </div>
          </div>
          <div className="form-grid">
            <label className="field field-span-2">
              <span>
                Title <em>optional on create · auto-generated if blank</em>
              </span>
              <input
                type="text"
                value={form.title}
                maxLength={240}
                placeholder="e.g. MWD + LWD — Patchawarra appraisal"
                onChange={(event) => setField("title", event.target.value)}
              />
            </label>
            <label className="field">
              <span>GADA review status</span>
              <select
                value={form.status}
                onChange={(event) =>
                  setField("status", event.target.value as ActivityStatus)
                }
              >
                {bootstrap.activity_statuses.map((status) => (
                  <option key={status.value} value={status.value}>
                    {status.label}
                  </option>
                ))}
              </select>
            </label>
            <div className="field field-static">
              <span>Duration</span>
              <strong>
                {dateSummary ? dateSummary.split(" · ")[1] : "Not set"}
              </strong>
            </div>
            <label className="field">
              <span>Start date</span>
              <input
                type="date"
                value={form.startDate}
                onChange={(event) => setField("startDate", event.target.value)}
              />
            </label>
            <label className="field">
              <span>End date</span>
              <input
                type="date"
                value={form.endDate}
                min={form.startDate || undefined}
                onChange={(event) => setField("endDate", event.target.value)}
              />
            </label>
            <label className="field field-span-2">
              <span>
                Notes <em>shown beneath the bar</em>
              </span>
              <textarea
                rows={3}
                value={form.notes}
                placeholder="Operational context, scope caveats, verification notes…"
                onChange={(event) => setField("notes", event.target.value)}
              />
            </label>
          </div>
        </section>

        <section className="form-section">
          <div className="form-section-head">
            <span className="section-index">02</span>
            <div>
              <h3>Hierarchy &amp; asset</h3>
              <p>
                Region → Country → Customer → Rig → Project. Changing a parent
                resets its dependent selections.
              </p>
            </div>
          </div>
          <div className="form-grid">
            <label className="field">
              <span>Region</span>
              <select
                value={form.regionId ?? ""}
                onChange={(event) =>
                  changeRegion(
                    event.target.value ? Number(event.target.value) : null,
                  )
                }
              >
                <option value="">Select region</option>
                {bootstrap.regions.map((region) => (
                  <option key={region.id} value={region.id}>
                    {region.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Country</span>
              <select
                value={form.countryId ?? ""}
                onChange={(event) =>
                  changeCountry(
                    event.target.value ? Number(event.target.value) : null,
                  )
                }
                disabled={countries.length === 0}
              >
                <option value="">
                  {countries.length === 0 ? "No countries in region" : "Select country"}
                </option>
                {countries.map((country) => (
                  <option key={country.id} value={country.id}>
                    {country.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Customer</span>
              <select
                value={form.customerId ?? ""}
                onChange={(event) =>
                  changeCustomer(
                    event.target.value ? Number(event.target.value) : null,
                  )
                }
                disabled={customers.length === 0}
              >
                <option value="">
                  {customers.length === 0 ? "No customers in country" : "Select customer"}
                </option>
                {customers.map((customer) => (
                  <option key={customer.id} value={customer.id}>
                    {customer.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Rig</span>
              <select
                value={form.rigId ?? ""}
                onChange={(event) =>
                  changeRig(
                    event.target.value ? Number(event.target.value) : null,
                  )
                }
                disabled={rigs.length === 0}
              >
                <option value="">
                  {rigs.length === 0 ? "No rigs for customer" : "Select rig"}
                </option>
                {rigs.map((rig) => (
                  <option key={rig.id} value={rig.id}>
                    {rig.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              <span>Project</span>
              <select
                value={form.projectId ?? ""}
                onChange={(event) =>
                  setField(
                    "projectId",
                    event.target.value ? Number(event.target.value) : null,
                  )
                }
                disabled={projects.length === 0}
              >
                <option value="">
                  {projects.length === 0 ? "No projects for rig" : "Select project"}
                </option>
                {projects.map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.name}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </section>

        <section className="form-section">
          <div className="form-section-head">
            <span className="section-index">03</span>
            <div>
              <h3>Service company &amp; scope</h3>
              <p>
                One company is one grouped Gantt bar. Select every service type
                delivered under this activity window.
              </p>
            </div>
          </div>
          <label className="field">
            <span>Service company</span>
            <select
              value={form.companyId ?? ""}
              onChange={(event) =>
                changeCompany(
                  event.target.value ? Number(event.target.value) : null,
                )
              }
            >
              <option value="">Select company</option>
              {bootstrap.companies.map((company) => (
                <option key={company.id} value={company.id}>
                  {company.name}
                  {company.is_active ? "" : " (inactive)"}
                </option>
              ))}
            </select>
          </label>

          {selectedCompany ? (
            <div className="company-offering">
              <span
                className="company-offering-swatch"
                style={{
                  background: selectedCompany.color,
                  boxShadow: `inset 0 0 0 2px ${selectedCompany.accent_color}`,
                }}
              />
              <div>
                <strong>{selectedCompany.name}</strong>
                <span>
                  Offers {offeredTypes.length} service type
                  {offeredTypes.length === 1 ? "" : "s"}
                  {!selectedCompany.is_active && " · directory entry inactive"}
                </span>
              </div>
            </div>
          ) : (
            <p className="field-hint">Select a company to see its services.</p>
          )}

          <div className="service-groups">
            {groupedTypes.map((entry) => (
              <div className="service-group" key={entry.group.value}>
                <span className="service-group-label">{entry.group.label}</span>
                <div className="service-chip-grid">
                  {entry.types.map((type) => {
                    const selected = form.serviceTypeIds.includes(type.id);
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
            {offeredTypes.length === 0 && (
              <p className="field-hint">
                This company has no services configured. Update the company
                directory first.
              </p>
            )}
          </div>
        </section>

        <section className="form-section">
          <div className="form-section-head">
            <span className="section-index">04</span>
            <div>
              <h3>Source &amp; traceability</h3>
              <p>
                Manual windows are GADA-owned. Sourced windows retain their
                external identity while local edits are captured as overrides.
              </p>
            </div>
          </div>
          <div className="form-grid">
            <label className="field">
              <span>Source system</span>
              <select
                value={form.sourceCode}
                onChange={(event) => setField("sourceCode", event.target.value)}
              >
                {bootstrap.source_systems.map((source) => (
                  <option key={source.id} value={source.code}>
                    {source.name}
                    {source.is_enabled ? "" : " (prepared)"}
                  </option>
                ))}
              </select>
            </label>
            {isSourced && (
              <label className="field">
                <span>External Source ID</span>
                <input
                  type="text"
                  value={form.externalId}
                  maxLength={160}
                  placeholder="ADI-… / partner record key"
                  onChange={(event) =>
                    setField("externalId", event.target.value)
                  }
                />
              </label>
            )}
            {isSourced && (
              <>
                <label className="field">
                  <span>Source status</span>
                  <input
                    type="text"
                    value={form.sourceStatus}
                    maxLength={80}
                    placeholder="e.g. Confirmed, Planned, Drilling"
                    onChange={(event) =>
                      setField("sourceStatus", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>Source confidence (0–1)</span>
                  <input
                    type="number"
                    min={0}
                    max={1}
                    step={0.01}
                    value={form.confidence}
                    placeholder="0.85"
                    onChange={(event) =>
                      setField("confidence", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>Source URL</span>
                  <input
                    type="url"
                    value={form.sourceUrl}
                    maxLength={1000}
                    placeholder="https://…"
                    onChange={(event) =>
                      setField("sourceUrl", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>Source version</span>
                  <input
                    type="text"
                    value={form.sourceVersion}
                    maxLength={80}
                    placeholder="e.g. 2026.12.02-2"
                    onChange={(event) =>
                      setField("sourceVersion", event.target.value)
                    }
                  />
                </label>
              </>
            )}
          </div>

          <div className="form-callout">
            <AlertIcon width={17} height={17} />
            <p>
              GADA never auto-deletes activities when ADI or another source stops
              reporting. A unique Source System + External Source ID prevents
              duplicates, and locally verified fields are preserved.
            </p>
          </div>

          {activity && (
            <div className="trace-card">
              <div className="trace-grid">
                <div>
                  <span>GADA activity ID</span>
                  <strong>{activity.gad_activity_id}</strong>
                </div>
                <div>
                  <span>Source system</span>
                  <strong>{activity.source_system.name}</strong>
                </div>
                <div>
                  <span>Sync status</span>
                  <strong>{syncLabel}</strong>
                </div>
                <div>
                  <span>Last synced</span>
                  <strong>{formatDateTime(activity.last_synced_at)}</strong>
                </div>
                <div>
                  <span>Source observed</span>
                  <strong>{formatDateTime(activity.source_observed_at)}</strong>
                </div>
                <div>
                  <span>Local verification</span>
                  <strong>
                    {activity.is_manually_verified
                      ? "Verified locally"
                      : "Not verified locally"}
                  </strong>
                </div>
                {activity.source_removed_at && (
                  <div>
                    <span>Source removed</span>
                    <strong>{formatDateTime(activity.source_removed_at)}</strong>
                  </div>
                )}
                <div>
                  <span>Field overrides</span>
                  <strong>{activity.field_override_count}</strong>
                </div>
              </div>

              <div className="override-panel">
                <div className="override-panel-head">
                  <strong>Field-level overrides</strong>
                  <span>
                    {loadingOverrides
                      ? "Loading…"
                      : `${overrides.length} recorded`}
                  </span>
                </div>
                {overrides.length > 0 ? (
                  <ul className="override-list">
                    {overrides.map((override) => (
                      <li key={override.id}>
                        <div className="override-field">
                          <code>{override.field_name}</code>
                          <span>{formatDateTime(override.overridden_at)}</span>
                        </div>
                        <div className="override-values">
                          <span>
                            <em>Source</em> {displayValue(override.source_value)}
                          </span>
                          <span>
                            <em>GADA</em> {displayValue(override.override_value)}
                          </span>
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="field-hint">
                    {loadingOverrides
                      ? "Fetching recorded changes…"
                      : "No field-level overrides recorded for this activity."}
                  </p>
                )}
              </div>
            </div>
          )}
        </section>
      </form>
    </Modal>
  );
}
