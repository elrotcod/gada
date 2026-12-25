import { useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import type {
  Activity,
  ActivityConflict,
  ActivityPayload,
  ActivityStatus,
  Bootstrap,
  Company,
  Customer,
  Override,
  Rig,
  Selection,
  ServiceType,
} from "../types";
import { ApiError, api } from "../api";
import {
  addDays,
  daysBetweenInclusive,
  formatDate,
  toISODate,
  todayUTC,
} from "../date";
import { Modal } from "./Modal";
import { AlertIcon, TrashIcon } from "./icons";
import { SearchSelect } from "./SearchSelect";
import type { SearchOption } from "./SearchSelect";
import { VerificationBadge } from "./VerificationBadge";
import { CompanyMultiSelect } from "./CompanyMultiSelect";
import { MasterQuickAdd } from "./MasterQuickAdd";
import type { QuickAddKind } from "./MasterQuickAdd";
import { PlaceholderTag } from "./PlaceholderTag";
import {
  isPlaceholderRig,
  isPlaceholderServiceCompany,
  isPlaceholderServiceType,
} from "../placeholders";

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
  onMasterChanged: () => void;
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
  companyIds: number[];
  primaryCompanyId: number | null;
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
  return (
    bootstrap.projects.find(
      (project) => project.rig_id === rigId && project.is_active !== false,
    ) ?? null
  );
}

function countryHasChain(bootstrap: Bootstrap, countryId: number): boolean {
  return bootstrap.rigs.some(
    (rig) => rig.country_id === countryId && rig.is_active !== false,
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

function pickRigForCustomer(bootstrap: Bootstrap, customerId: number) {
  const options = bootstrap.rigs.filter(
    (rig) => rig.customer_id === customerId && rig.is_active !== false,
  );
  return (
    options.find((rig) => projectForRig(bootstrap, rig.id) != null) ??
    options[0] ??
    null
  );
}

function pickRigForCountry(
  bootstrap: Bootstrap,
  countryId: number,
  customerId: number | null,
) {
  const options = bootstrap.rigs.filter(
    (rig) =>
      rig.country_id === countryId &&
      rig.is_active !== false &&
      (customerId == null ||
        rig.customer_id === customerId ||
        rig.customer_id == null),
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
  const rig = country ? pickRigForCountry(bootstrap, country.id, null) : null;
  const customer = rig?.customer_id != null
    ? bootstrap.customers.find((item) => item.id === rig.customer_id) ?? null
    : null;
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
    const rig = country ? pickRigForCountry(bootstrap, country.id, null) : null;
    customerId = rig?.customer_id ?? null;
    rigId = rig?.id ?? null;
    projectId = rig ? projectForRig(bootstrap, rig.id)?.id ?? null : null;
  } else if (selection.level === "country") {
    const country = bootstrap.countries.find((item) => item.id === selection.id);
    if (country) {
      regionId = country.region_id;
      countryId = country.id;
      const rig = pickRigForCountry(bootstrap, country.id, null);
      customerId = rig?.customer_id ?? null;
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
      const rig = country
        ? pickRigForCountry(bootstrap, country.id, customer.id)
        : pickRigForCustomer(bootstrap, customer.id);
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
    companyIds: company ? [company.id] : [],
    primaryCompanyId: company?.id ?? null,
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
    companyIds:
      activity.service_companies?.length > 0
        ? activity.service_companies.map((company) => company.id)
        : [activity.service_company_id],
    primaryCompanyId: activity.service_company_id,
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

function formSignature(form: FormState): string {
  return JSON.stringify({
    ...form,
    companyIds: [...form.companyIds].sort((a, b) => a - b),
    serviceTypeIds: [...form.serviceTypeIds].sort((a, b) => a - b),
  });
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
  onMasterChanged,
}: ActivityModalProps) {
  const [refs, setRefs] = useState<Bootstrap>(bootstrap);
  const bootstrapRef = useRef(bootstrap);
  const [form, setForm] = useState<FormState>(() =>
    buildCreateForm(bootstrap, selection),
  );
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [overrides, setOverrides] = useState<Override[]>([]);
  const [loadingOverrides, setLoadingOverrides] = useState(false);
  const [quickAdd, setQuickAdd] = useState<QuickAddKind | null>(null);
  const [conflicts, setConflicts] = useState<ActivityConflict[]>([]);
  const [initialForm, setInitialForm] = useState<FormState>(() =>
    buildCreateForm(bootstrap, selection),
  );

  useEffect(() => {
    bootstrapRef.current = bootstrap;
    setRefs(bootstrap);
  }, [bootstrap]);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setConflicts([]);
    setSaving(false);
    setDeleting(false);
    setOverrides([]);
    setQuickAdd(null);
    const nextForm = activity
      ? buildEditForm(activity)
      : buildCreateForm(bootstrapRef.current, selection);
    setForm(nextForm);
    setInitialForm(nextForm);

    if (
      activity &&
      activity.source_system.code !== "MANUAL" &&
      activity.source_system.code !== "SAMPLE"
    ) {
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
  }, [open, activity, selection]);

  const countries = useMemo(
    () =>
      refs.countries.filter(
        (country) => country.region_id === form.regionId,
      ),
    [refs.countries, form.regionId],
  );
  const originalCustomerId = activity?.customer_id ?? null;
  const originalRigId = activity?.rig_id ?? null;
  const originalProjectId = activity?.project_id ?? null;
  const customers = useMemo(
    () => {
      const rigCustomers = new Set(
        refs.rigs
          .filter((rig) => rig.country_id === form.countryId)
          .map((rig) => rig.customer_id)
          .filter((id): id is number => id != null),
      );
      return refs.customers
        .filter(
          (customer) =>
            customer.country_id === form.countryId &&
            (customer.is_active !== false ||
              customer.id === form.customerId ||
              customer.id === originalCustomerId),
        )
        .sort((a, b) => {
          const aLinked = rigCustomers.has(a.id) ? 0 : 1;
          const bLinked = rigCustomers.has(b.id) ? 0 : 1;
          return aLinked - bLinked || a.name.localeCompare(b.name);
        });
    },
    [
      refs.customers,
      refs.rigs,
      form.countryId,
      form.customerId,
      originalCustomerId,
    ],
  );
  const rigs = useMemo(
    () =>
      refs.rigs
        .filter(
          (rig) =>
            rig.country_id === form.countryId &&
            (rig.is_active !== false ||
              rig.id === form.rigId ||
              rig.id === originalRigId),
        )
        .sort((a, b) => {
          const aMatches =
            form.customerId != null && a.customer_id === form.customerId ? 0 : 1;
          const bMatches =
            form.customerId != null && b.customer_id === form.customerId ? 0 : 1;
          return aMatches - bMatches || a.name.localeCompare(b.name);
        }),
    [refs.rigs, form.customerId, form.countryId, form.rigId, originalRigId],
  );
  const projects = useMemo(
    () =>
      refs.projects.filter(
        (project) =>
          project.rig_id === form.rigId &&
          (project.is_active !== false ||
            project.id === form.projectId ||
            project.id === originalProjectId),
      ),
    [refs.projects, form.rigId, form.projectId, originalProjectId],
  );
  const selectedCompanies = useMemo(
    () =>
      form.companyIds
        .map((id) => refs.companies.find((company) => company.id === id))
        .filter((company): company is Company => company != null),
    [refs.companies, form.companyIds],
  );
  const selectedCompany =
    selectedCompanies.find(
      (company) => company.id === form.primaryCompanyId,
    ) ??
    selectedCompanies[0] ??
    null;
  const offeredTypes = useMemo(() => {
    const byId = new Map<number, ServiceType>();
    for (const company of selectedCompanies) {
      for (const type of company.service_types) byId.set(type.id, type);
    }
    return [...byId.values()];
  }, [selectedCompanies]);
  const legacyTypes = useMemo(() => {
    const offered = new Set(offeredTypes.map((type) => type.id));
    return form.serviceTypeIds
      .filter((id) => !offered.has(id))
      .map((id) => refs.service_types.find((type) => type.id === id))
      .filter((type): type is ServiceType => type != null);
  }, [form.serviceTypeIds, offeredTypes, refs.service_types]);
  const groupedTypes = refs.service_groups
    .map((group) => ({
      group,
      types: offeredTypes
        .filter((type) => type.group === group.value)
        .sort((a, b) => a.sort_order - b.sort_order || a.code.localeCompare(b.code)),
    }))
    .filter((entry) => entry.types.length > 0);
  const selectedRig =
    refs.rigs.find((rig) => rig.id === form.rigId) ?? null;
  const selectedCustomer =
    refs.customers.find((customer) => customer.id === form.customerId) ?? null;
  const selectedProject =
    refs.projects.find((project) => project.id === form.projectId) ?? null;
  const customerOptions = useMemo<SearchOption[]>(() => {
    const list = [...customers];
    if (
      selectedCustomer &&
      !list.some((customer) => customer.id === selectedCustomer.id)
    ) {
      list.push(selectedCustomer);
    }
    return list.map((customer) => ({
      id: customer.id,
      label: customer.name,
      hint: [customer.code, customer.is_active === false ? "Inactive" : null]
        .filter(Boolean)
        .join(" · "),
      searchText: [
        customer.code,
        customer.is_active === false ? "inactive" : "",
      ]
        .filter(Boolean)
        .join(" "),
      badge: (
        <VerificationBadge
          status={customer.verification_status}
          title={
            customer.source_url
              ? `Source: ${customer.source_url}`
              : "No source URL recorded"
          }
        />
      ),
    }));
  }, [customers, selectedCustomer]);
  const rigOptions = useMemo<SearchOption[]>(() => {
    const list = [...rigs];
    if (selectedRig && !list.some((rig) => rig.id === selectedRig.id)) {
      list.push(selectedRig);
    }
    return list.map((rig) => ({
      id: rig.id,
      label: rig.name,
      hint: [
        rig.rig_owner?.name ?? "Owner not recorded",
        rig.rig_type,
        rig.location,
        rig.is_active === false ? "Inactive" : null,
      ]
        .filter(Boolean)
        .join(" · "),
      searchText: [
        rig.code,
        rig.contractor,
        rig.rig_owner?.name,
        rig.rig_type,
        rig.location,
        rig.is_active === false ? "inactive" : "",
        refs.customers.find((customer) => customer.id === rig.customer_id)
          ?.name,
      ]
        .filter(Boolean)
        .join(" "),
      badge: (
        <span className="search-select-option-badges">
          {isPlaceholderRig(rig) && <PlaceholderTag />}
          <VerificationBadge
            status={rig.verification_status}
            title={
              rig.source_url
                ? `Source: ${rig.source_url}`
                : "No source URL recorded"
            }
          />
        </span>
      ),
    }));
  }, [rigs, selectedRig, refs.customers]);
  const projectOptions = useMemo<SearchOption[]>(() => {
    const list = [...projects];
    if (
      selectedProject &&
      !list.some((project) => project.id === selectedProject.id)
    ) {
      list.push(selectedProject);
    }
    return list.map((project) => ({
      id: project.id,
      label: project.name,
      hint: [
        project.code,
        project.is_active === false ? "Inactive" : null,
        project.description,
      ]
        .filter(Boolean)
        .join(" · "),
      searchText: [
        project.code,
        project.description,
        project.is_active === false ? "inactive" : "",
      ]
        .filter(Boolean)
        .join(" "),
    }));
  }, [projects, selectedProject]);
  const syncLabel =
    bootstrap.sync_statuses.find(
      (status) => status.value === activity?.sync_status,
    )?.label ?? activity?.sync_status;
  const isSourced =
    form.sourceCode !== "MANUAL" && form.sourceCode !== "SAMPLE";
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

  const dirty = useMemo(
    () => formSignature(form) !== formSignature(initialForm),
    [form, initialForm],
  );

  function requestClose(): void {
    if (saving || deleting) return;
    // A quick-add panel is a child of this dialog: close it first so the
    // activity form (and any unsaved work in it) is never lost by accident.
    if (quickAdd) {
      setQuickAdd(null);
      return;
    }
    if (dirty) {
      const confirmed = window.confirm(
        "Discard unsaved changes to this activity?",
      );
      if (!confirmed) return;
    }
    onClose();
  }

  function changeRegion(regionId: number | null): void {
    const country =
      regionId != null ? pickCountry(refs, regionId) : null;
    const rig = country
      ? pickRigForCountry(refs, country.id, null)
      : null;
    const project = rig ? projectForRig(refs, rig.id) : null;
    setForm((previous) => ({
      ...previous,
      regionId,
      countryId: country?.id ?? null,
      customerId: rig?.customer_id ?? null,
      rigId: rig?.id ?? null,
      projectId: project?.id ?? null,
    }));
  }

  function changeCountry(countryId: number | null): void {
    const country =
      countryId != null
        ? refs.countries.find((item) => item.id === countryId) ?? null
        : null;
    const rig = country ? pickRigForCountry(refs, country.id, null) : null;
    const project = rig ? projectForRig(refs, rig.id) : null;
    setForm((previous) => ({
      ...previous,
      regionId: country?.region_id ?? previous.regionId,
      countryId,
      customerId: rig?.customer_id ?? null,
      rigId: rig?.id ?? null,
      projectId: project?.id ?? null,
    }));
  }

  function changeCustomer(customerId: number | null): void {
    if (customerId == null) {
      const rig = refs.rigs.find((item) => item.id === form.rigId) ?? null;
      if (rig && rig.customer_id != null) {
        const owner = refs.customers.find(
          (customer) => customer.id === rig.customer_id,
        );
        setError(
          `Customer cannot be cleared while rig '${rig.name}' belongs to ${
            owner?.name ?? "a customer"
          }. Clear Rig or select a rig without a customer first.`,
        );
        return;
      }
      setError(null);
      setForm((previous) => ({ ...previous, customerId: null }));
      return;
    }
    const rig = pickRigForCountry(refs, form.countryId as number, customerId);
    const project = rig ? projectForRig(refs, rig.id) : null;
    setError(null);
    setForm((previous) => ({
      ...previous,
      customerId,
      rigId: rig?.id ?? null,
      projectId: project?.id ?? null,
    }));
  }

  function changeRig(rigId: number | null): void {
    if (rigId == null) {
      // Clearing the rig preserves region/country/customer and removes the
      // rig-scoped project.
      setError(null);
      setForm((previous) => ({
        ...previous,
        rigId: null,
        projectId: null,
      }));
      return;
    }
    const rig = refs.rigs.find((item) => item.id === rigId) ?? null;
    const country = rig
      ? refs.countries.find((item) => item.id === rig.country_id) ?? null
      : null;
    const project = rig ? projectForRig(refs, rig.id) : null;
    setError(null);
    setForm((previous) => ({
      ...previous,
      regionId: country?.region_id ?? previous.regionId,
      countryId: rig?.country_id ?? previous.countryId,
      // The non-operational UNASSIGNED Rig placeholder has no customer link;
      // selecting it must not clear an existing Customer.
      customerId: rig
        ? isPlaceholderRig(rig)
          ? previous.customerId
          : rig.customer_id
        : previous.customerId,
      rigId,
      projectId: project?.id ?? null,
    }));
  }

  function changePrimaryCompany(companyId: number | null): void {
    if (companyId == null) return;
    setForm((previous) =>
      previous.companyIds.includes(companyId)
        ? { ...previous, primaryCompanyId: companyId }
        : previous,
    );
  }

  function changeCompanies(companyIds: number[]): void {
    setForm((previous) => {
      if (companyIds.length === 0) return previous;
      const primaryCompanyId =
        previous.primaryCompanyId != null &&
        companyIds.includes(previous.primaryCompanyId)
          ? previous.primaryCompanyId
          : companyIds[0];
      // Editing preserves every linked service type so nothing is silently
      // removed when the company selection changes; legacy types stay
      // visible and removable in the UI.
      if (activity) {
        return { ...previous, companyIds, primaryCompanyId };
      }
      const offered = new Set(
        companyIds.flatMap(
          (id) =>
            refs.companies
              .find((company) => company.id === id)
              ?.service_types.map((type) => type.id) ?? [],
        ),
      );
      const kept = previous.serviceTypeIds.filter((id) => offered.has(id));
      return {
        ...previous,
        companyIds,
        primaryCompanyId,
        serviceTypeIds:
          kept.length > 0
            ? kept
            : offered.size > 0
              ? [offered.values().next().value as number]
              : [],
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

  async function handleQuickAddCreated(
    kind: QuickAddKind,
    record: Customer | Rig | Company,
  ): Promise<void> {
    setQuickAdd(null);
    let next = refs;
    try {
      next = await api.bootstrap();
      setRefs(next);
    } catch {
      // Keep the local reference set; the record itself was created.
    }
    if (kind === "customer") {
      const customer = record as Customer;
      const country =
        next.countries.find((item) => item.id === customer.country_id) ?? null;
      setForm((previous) => ({
        ...previous,
        regionId: country?.region_id ?? previous.regionId,
        countryId: customer.country_id,
        customerId: customer.id,
        // A brand-new customer has no rigs yet; never retain an unrelated rig
        // or project from the previous hierarchy.
        rigId: null,
        projectId: null,
      }));
    } else if (kind === "rig") {
      const rig = record as Rig;
      const country =
        next.countries.find((item) => item.id === rig.country_id) ?? null;
      setForm((previous) => ({
        ...previous,
        regionId: country?.region_id ?? previous.regionId,
        countryId: rig.country_id,
        // The rig's own customer link is authoritative.
        customerId: rig.customer_id,
        rigId: rig.id,
        projectId: null,
      }));
    } else {
      const company = record as Company;
      const companyForId = (id: number) =>
        next.companies.find((item) => item.id === id) ??
        (id === company.id ? company : null);
      setForm((previous) => {
        const companyIds = previous.companyIds.includes(company.id)
          ? previous.companyIds
          : [...previous.companyIds, company.id];
        const primaryCompanyId =
          previous.primaryCompanyId ?? companyIds[0] ?? null;
        if (activity) {
          return { ...previous, companyIds, primaryCompanyId };
        }
        const offered = new Set(
          companyIds.flatMap(
            (id) =>
              companyForId(id)?.service_types.map((type) => type.id) ?? [],
          ),
        );
        const kept = previous.serviceTypeIds.filter((id) => offered.has(id));
        return {
          ...previous,
          companyIds,
          primaryCompanyId,
          serviceTypeIds:
            kept.length > 0
              ? kept
              : offered.size > 0
                ? [offered.values().next().value as number]
                : [],
        };
      });
    }
    onMasterChanged();
  }

  function validate(): string | null {
    if (
      form.regionId == null ||
      form.countryId == null ||
      form.rigId == null
    ) {
      return "Complete the region, country and rig selection.";
    }
    if (form.companyIds.length === 0) return "Select at least one service company.";
    if (form.serviceTypeIds.length === 0) {
      return "Select at least one service type offered by the selected companies.";
    }
    const offered = new Set(offeredTypes.map((type) => type.id));
    // Existing activity links (for example a retained "OTHER") remain valid
    // even when the linked companies do not currently offer that type.
    const retained = new Set(
      activity?.service_types.map((type) => type.id) ?? [],
    );
    const unsupported = form.serviceTypeIds.filter(
      (id) => !offered.has(id) && !retained.has(id),
    );
    if (unsupported.length > 0) {
      return "One or more service types are not offered by the selected companies.";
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
      setConflicts([]);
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
      customer_id: form.customerId,
      rig_id: form.rigId as number,
      project_id: form.projectId,
      service_company_id: form.primaryCompanyId ?? form.companyIds[0],
      service_company_ids: form.companyIds,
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
    setConflicts([]);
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
      setConflicts(
        submitError instanceof ApiError ? submitError.conflicts : [],
      );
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
    setConflicts([]);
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
      onClose={requestClose}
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
              onClick={requestClose}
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
            <div className="form-alert-body">
              <span>{error}</span>
              {conflicts.length > 0 && (
                <ul className="conflict-list">
                  {conflicts.map((conflict) => (
                    <li key={conflict.activity_id}>
                      <strong>{conflict.gad_activity_id}</strong>{" "}
                      <span>{conflict.title}</span>
                      <em>
                        {formatDate(conflict.start_date)} →{" "}
                        {formatDate(conflict.end_date)}
                      </em>
                    </li>
                  ))}
                </ul>
              )}
            </div>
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
            <div className="field">
              <SearchSelect
                label="Customer / operator"
                value={form.customerId}
                options={customerOptions}
                placeholder={
                  form.countryId == null
                    ? "Select a country first"
                    : customerOptions.length === 0
                      ? "No customers in this country"
                      : "Search customers or operators…"
                }
                disabled={form.countryId == null}
                onChange={changeCustomer}
                onCreate={() => setQuickAdd("customer")}
                createLabel="Add customer / operator"
              />
              <span className="field-hint">
                Optional. Auto-filled from the rig's verified customer link.
              </span>
            </div>
            <div className="field">
              <SearchSelect
                label="Drilling rig"
                value={form.rigId}
                options={rigOptions}
                placeholder={
                  form.countryId == null
                    ? "Select a country first"
                    : rigOptions.length === 0
                      ? "No rigs in this country"
                      : "Search rigs, owners or types…"
                }
                disabled={form.countryId == null}
                onChange={changeRig}
                onCreate={() => setQuickAdd("rig")}
                createLabel="Add drilling rig"
              />
              <span className="field-hint">
                Search by rig, owner/contractor, type or location.
              </span>
            </div>
            <div className="field">
              <SearchSelect
                label="Project"
                value={form.projectId}
                options={projectOptions}
                placeholder={
                  form.rigId == null
                    ? "Select a rig first"
                    : projectOptions.length === 0
                      ? "No project for rig"
                      : "Search projects or codes…"
                }
                disabled={form.rigId == null || projectOptions.length === 0}
                onChange={(projectId) => setField("projectId", projectId)}
              />
              <span className="field-hint">
                Optional. Projects linked to the selected drilling rig.
              </span>
            </div>

            {(selectedRig || selectedCustomer) && (
              <div className="field field-span-2 master-summary">
                {selectedRig && (
                  <div className="master-summary-row">
                    <strong>{selectedRig.name}</strong>
                    {isPlaceholderRig(selectedRig) && <PlaceholderTag />}
                    <VerificationBadge
                      status={selectedRig.verification_status}
                      title={
                        selectedRig.source_url
                          ? `Source: ${selectedRig.source_url}`
                          : "No source URL recorded"
                      }
                    />
                    <span>
                      Owner / contractor:{" "}
                      {selectedRig.rig_owner?.name ??
                        selectedRig.contractor ??
                        "unknown"}
                    </span>
                    {selectedRig.rig_type && (
                      <span>Type: {selectedRig.rig_type}</span>
                    )}
                    {selectedRig.location && (
                      <span>Location: {selectedRig.location}</span>
                    )}
                    {selectedRig.source_url && (
                      <a
                        href={selectedRig.source_url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Verify source
                      </a>
                    )}
                  </div>
                )}
                {selectedCustomer && (
                  <div className="master-summary-row">
                    <strong>{selectedCustomer.name}</strong>
                    <VerificationBadge
                      status={selectedCustomer.verification_status}
                      title={
                        selectedCustomer.source_url
                          ? `Source: ${selectedCustomer.source_url}`
                          : "No source URL recorded"
                      }
                    />
                    <span>Customer / operator</span>
                    {selectedCustomer.source_url && (
                      <a
                        href={selectedCustomer.source_url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Verify source
                      </a>
                    )}
                  </div>
                )}
                {selectedProject && (
                  <span className="field-hint">
                    Project: {selectedProject.name}
                  </span>
                )}
              </div>
            )}

            {quickAdd && quickAdd !== "company" && (
              <div className="field-span-2">
                <MasterQuickAdd
                  kind={quickAdd}
                  bootstrap={refs}
                  countryId={form.countryId}
                  customerId={form.customerId}
                  onCancel={() => setQuickAdd(null)}
                  onCreated={(record) =>
                    void handleQuickAddCreated(quickAdd, record)
                  }
                  onToast={onToast}
                />
              </div>
            )}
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
          <div className="field">
            <span className="field-label">Service companies</span>
            <CompanyMultiSelect
              companies={refs.companies}
              selectedIds={form.companyIds}
              primaryId={form.primaryCompanyId}
              onChange={(ids) => changeCompanies(ids)}
              onPrimaryChange={changePrimaryCompany}
              onCreate={() => setQuickAdd("company")}
            />
            <span className="field-hint">
              The stored primary company is preserved when editing. Every
              selected company produces a Gantt bar, and service types are
              validated against the union of their configured offerings.
            </span>
          </div>

          {quickAdd === "company" && (
            <div>
              <MasterQuickAdd
                kind="company"
                bootstrap={refs}
                countryId={form.countryId}
                customerId={form.customerId}
                onCancel={() => setQuickAdd(null)}
                onCreated={(record) => void handleQuickAddCreated("company", record)}
                onToast={onToast}
              />
            </div>
          )}

          {selectedCompanies.length > 0 ? (
            <div className="company-offering">
              <span
                className="company-offering-swatch"
                style={{
                  background: selectedCompany?.color ?? "#334155",
                  boxShadow: `inset 0 0 0 2px ${selectedCompany?.accent_color ?? "#94A3B8"}`,
                }}
              />
              <div>
                <strong>
                  {selectedCompanies.map((company) => company.name).join(" + ")}
                </strong>
                {selectedCompanies.some(isPlaceholderServiceCompany) && (
                  <PlaceholderTag />
                )}
                <span>
                  {offeredTypes.length} service type
                  {offeredTypes.length === 1 ? "" : "s"} across{" "}
                  {selectedCompanies.length} compan
                  {selectedCompanies.length === 1 ? "y" : "ies"} · primary{" "}
                  {selectedCompany?.name}
                </span>
                <span className="verified-company-row">
                  {selectedCompanies.map((company) => (
                    <VerificationBadge
                      key={company.id}
                      status={company.verification_status}
                      title={
                        company.source_url
                          ? `${company.name}: ${company.source_url}`
                          : `${company.name}: no source URL recorded`
                      }
                    />
                  ))}
                </span>
              </div>
            </div>
          ) : (
            <p className="field-hint">
              Select at least one company to see the services it offers.
            </p>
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
                        {isPlaceholderServiceType(type) && <PlaceholderTag />}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
            {legacyTypes.length > 0 && (
              <div className="service-group service-group-legacy">
                <span className="service-group-label">
                  Linked but not currently offered
                </span>
                <div className="service-chip-grid">
                  {legacyTypes.map((type) => {
                    const selected = form.serviceTypeIds.includes(type.id);
                    return (
                      <button
                        key={type.id}
                        type="button"
                        className={`service-chip ${selected ? "selected" : ""}`}
                        aria-pressed={selected}
                        title="Retained from the activity's stored links. Click to remove it."
                        onClick={() => toggleServiceType(type.id)}
                      >
                        <span className="service-chip-code">{type.code}</span>
                        <span>{type.name}</span>
                        {isPlaceholderServiceType(type) && <PlaceholderTag />}
                        <span className="service-chip-flag">not offered</span>
                      </button>
                    );
                  })}
                </div>
                <p className="field-hint">
                  Retained from the activity's stored links. Click a selected
                  chip to remove it.
                </p>
              </div>
            )}
            {offeredTypes.length === 0 && legacyTypes.length === 0 && (
              <p className="field-hint">
                The selected companies have no services configured. Update the
                company directory or add a service type.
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
                {bootstrap.source_systems
                  .filter(
                    (source) =>
                      source.code !== "SAMPLE" ||
                      activity?.source_system.code === "SAMPLE",
                  )
                  .map((source) => (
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
