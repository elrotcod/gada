import { useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import type {
  Bootstrap,
  Customer,
  CustomerPayload,
  Project,
  ProjectPayload,
  Rig,
  RigPayload,
  VerificationStatus,
} from "../types";
import { api } from "../api";
import { Modal } from "./Modal";
import { AlertIcon, PlusIcon } from "./icons";

type ToastTone = "success" | "error" | "info";
type TabKey = "customers" | "rigs" | "projects";

interface MasterDataManagerProps {
  open: boolean;
  bootstrap: Bootstrap;
  onClose: () => void;
  onChanged: () => void;
  onToast: (tone: ToastTone, message: string) => void;
}

interface CustomerForm {
  name: string;
  code: string;
  countryId: number | null;
  website: string;
  sourceUrl: string;
  verificationStatus: VerificationStatus;
  notes: string;
  isActive: boolean;
}

interface RigForm {
  name: string;
  code: string;
  countryId: number | null;
  customerId: number | null;
  rigOwnerId: number | null;
  contractor: string;
  rigType: string;
  location: string;
  waterDepthFt: string;
  website: string;
  sourceUrl: string;
  verificationStatus: VerificationStatus;
  notes: string;
  isActive: boolean;
}

interface ProjectForm {
  name: string;
  code: string;
  rigId: number | null;
  customerId: number | null;
  description: string;
  isActive: boolean;
}

const VERIFICATION_OPTIONS: { value: VerificationStatus; label: string }[] = [
  { value: "VERIFIED", label: "Verified" },
  { value: "PARTIALLY_VERIFIED", label: "Partially verified" },
  { value: "UNVERIFIED", label: "Unverified" },
];

function errorText(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "Could not save the record. Please try again.";
}

function sortByName<T extends { name: string }>(list: T[]): T[] {
  return [...list].sort((a, b) => a.name.localeCompare(b.name));
}

function formatVerified(value: string | null): string {
  if (!value) return "Not recorded";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString("en-AU", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function defaultCountryId(bootstrap: Bootstrap): number | null {
  return (
    bootstrap.countries.find((country) => country.code === "AU")?.id ??
    bootstrap.countries[0]?.id ??
    null
  );
}

function blankCustomerForm(bootstrap: Bootstrap): CustomerForm {
  return {
    name: "",
    code: "",
    countryId: defaultCountryId(bootstrap),
    website: "",
    sourceUrl: "",
    verificationStatus: "UNVERIFIED",
    notes: "",
    isActive: true,
  };
}

function customerFormFrom(customer: Customer): CustomerForm {
  return {
    name: customer.name,
    code: customer.code,
    countryId: customer.country_id,
    website: customer.website ?? "",
    sourceUrl: customer.source_url ?? "",
    verificationStatus: customer.verification_status,
    notes: customer.notes ?? "",
    isActive: customer.is_active,
  };
}

function blankRigForm(bootstrap: Bootstrap): RigForm {
  return {
    name: "",
    code: "",
    countryId: defaultCountryId(bootstrap),
    customerId: null,
    rigOwnerId: null,
    contractor: "",
    rigType: "",
    location: "",
    waterDepthFt: "",
    website: "",
    sourceUrl: "",
    verificationStatus: "UNVERIFIED",
    notes: "",
    isActive: true,
  };
}

function rigFormFrom(rig: Rig): RigForm {
  return {
    name: rig.name,
    code: rig.code,
    countryId: rig.country_id,
    customerId: rig.customer_id,
    rigOwnerId: rig.rig_owner_id,
    contractor: rig.contractor ?? "",
    rigType: rig.rig_type ?? "",
    location: rig.location ?? "",
    waterDepthFt: rig.water_depth_ft == null ? "" : String(rig.water_depth_ft),
    website: rig.website ?? "",
    sourceUrl: rig.source_url ?? "",
    verificationStatus: rig.verification_status,
    notes: rig.notes ?? "",
    isActive: rig.is_active,
  };
}

function blankProjectForm(rigs: Rig[]): ProjectForm {
  const rig = rigs[0] ?? null;
  return {
    name: "",
    code: "",
    rigId: rig?.id ?? null,
    customerId: rig?.customer_id ?? null,
    description: "",
    isActive: true,
  };
}

function projectFormFrom(project: Project): ProjectForm {
  return {
    name: project.name,
    code: project.code,
    rigId: project.rig_id,
    customerId: project.customer_id,
    description: project.description ?? "",
    isActive: project.is_active,
  };
}

function EvidenceFields({
  form,
  onChange,
}: {
  form: {
    website: string;
    sourceUrl: string;
    verificationStatus: VerificationStatus;
    notes: string;
  };
  onChange: (field: "website" | "sourceUrl" | "verificationStatus" | "notes", value: string) => void;
}) {
  return (
    <>
      <label className="field">
        <span>
          Website <em>optional</em>
        </span>
        <input
          type="url"
          value={form.website}
          maxLength={500}
          placeholder="https://…"
          onChange={(event) => onChange("website", event.target.value)}
        />
      </label>
      <label className="field">
        <span>
          Source URL <em>required to claim VERIFIED</em>
        </span>
        <input
          type="url"
          value={form.sourceUrl}
          maxLength={1000}
          placeholder="https://…"
          onChange={(event) => onChange("sourceUrl", event.target.value)}
        />
      </label>
      <label className="field">
        <span>Verification status</span>
        <select
          value={form.verificationStatus}
          onChange={(event) =>
            onChange("verificationStatus", event.target.value)
          }
        >
          {VERIFICATION_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
      <label className="field field-span-2">
        <span>Verification notes</span>
        <textarea
          rows={2}
          value={form.notes}
          placeholder="Evidence caveats, unverified fields, source observations…"
          onChange={(event) => onChange("notes", event.target.value)}
        />
      </label>
    </>
  );
}

function ActiveToggle({
  checked,
  onChange,
  title,
  description,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  title: string;
  description: string;
}) {
  return (
    <label className="toggle-field">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      <span className="toggle-track" aria-hidden="true">
        <span />
      </span>
      <span className="toggle-copy">
        <strong>{title}</strong>
        <em>{description}</em>
      </span>
    </label>
  );
}

export function MasterDataManager({
  open,
  bootstrap,
  onClose,
  onChanged,
  onToast,
}: MasterDataManagerProps) {
  const [tab, setTab] = useState<TabKey>("customers");
  const wasOpen = useRef(false);

  const [customers, setCustomers] = useState<Customer[]>([]);
  const [rigs, setRigs] = useState<Rig[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);

  const [customerEditingId, setCustomerEditingId] = useState<number | null>(null);
  const [customerForm, setCustomerForm] = useState<CustomerForm>(() =>
    blankCustomerForm(bootstrap),
  );
  const [customerError, setCustomerError] = useState<string | null>(null);
  const [savingCustomer, setSavingCustomer] = useState(false);

  const [rigEditingId, setRigEditingId] = useState<number | null>(null);
  const [rigForm, setRigForm] = useState<RigForm>(() =>
    blankRigForm(bootstrap),
  );
  const [rigError, setRigError] = useState<string | null>(null);
  const [savingRig, setSavingRig] = useState(false);

  const [projectEditingId, setProjectEditingId] = useState<number | null>(null);
  const [projectForm, setProjectForm] = useState<ProjectForm>(() =>
    blankProjectForm([]),
  );
  const [projectError, setProjectError] = useState<string | null>(null);
  const [savingProject, setSavingProject] = useState(false);

  useEffect(() => {
    if (!open) {
      wasOpen.current = false;
      return;
    }
    if (wasOpen.current) return;
    wasOpen.current = true;

    const nextCustomers = sortByName(bootstrap.customers);
    const nextRigs = sortByName(bootstrap.rigs);
    const nextProjects = sortByName(bootstrap.projects);
    setCustomers(nextCustomers);
    setRigs(nextRigs);
    setProjects(nextProjects);
    setTab("customers");

    setCustomerError(null);
    setSavingCustomer(false);
    const firstCustomer = nextCustomers[0] ?? null;
    setCustomerEditingId(firstCustomer?.id ?? null);
    setCustomerForm(
      firstCustomer
        ? customerFormFrom(firstCustomer)
        : blankCustomerForm(bootstrap),
    );

    setRigError(null);
    setSavingRig(false);
    const firstRig = nextRigs[0] ?? null;
    setRigEditingId(firstRig?.id ?? null);
    setRigForm(firstRig ? rigFormFrom(firstRig) : blankRigForm(bootstrap));

    setProjectError(null);
    setSavingProject(false);
    const firstProject = nextProjects[0] ?? null;
    setProjectEditingId(firstProject?.id ?? null);
    setProjectForm(
      firstProject ? projectFormFrom(firstProject) : blankProjectForm(nextRigs),
    );
  }, [open, bootstrap]);

  const countries = useMemo(
    () => [...bootstrap.countries].sort((a, b) => a.name.localeCompare(b.name)),
    [bootstrap.countries],
  );
  const rigOwners = useMemo(
    () =>
      [...bootstrap.rig_owners].sort((a, b) => a.name.localeCompare(b.name)),
    [bootstrap.rig_owners],
  );

  const selectedCustomer =
    customerEditingId != null
      ? customers.find((customer) => customer.id === customerEditingId) ?? null
      : null;
  const selectedRig =
    rigEditingId != null
      ? rigs.find((rig) => rig.id === rigEditingId) ?? null
      : null;
  const selectedProject =
    projectEditingId != null
      ? projects.find((project) => project.id === projectEditingId) ?? null
      : null;

  const countryName = (countryId: number | null) =>
    countries.find((country) => country.id === countryId)?.name ?? "Unknown country";
  const customerName = (id: number | null) =>
    customers.find((customer) => customer.id === id)?.name ?? null;
  const rigName = (id: number | null) =>
    rigs.find((rig) => rig.id === id)?.name ?? null;

  const rigCustomerOptions = useMemo(() => {
    const list = customers.filter(
      (customer) => customer.country_id === rigForm.countryId,
    );
    if (
      rigForm.customerId != null &&
      !list.some((customer) => customer.id === rigForm.customerId)
    ) {
      const current = customers.find(
        (customer) => customer.id === rigForm.customerId,
      );
      if (current) list.push(current);
    }
    return sortByName(list);
  }, [customers, rigForm.countryId, rigForm.customerId]);

  const projectRig =
    rigs.find((rig) => rig.id === projectForm.rigId) ?? null;
  const projectCustomerOptions = useMemo(() => {
    if (!projectRig) return [];
    const list =
      projectRig.customer_id != null
        ? customers.filter(
            (customer) => customer.id === projectRig.customer_id,
          )
        : customers.filter(
            (customer) => customer.country_id === projectRig.country_id,
          );
    if (
      projectForm.customerId != null &&
      !list.some((customer) => customer.id === projectForm.customerId)
    ) {
      const current = customers.find(
        (customer) => customer.id === projectForm.customerId,
      );
      if (current) list.push(current);
    }
    return sortByName(list);
  }, [projectRig, customers, projectForm.customerId]);

  // -------------------------------------------------------------------------
  // Customers / operators
  // -------------------------------------------------------------------------

  function setCustomerField<K extends keyof CustomerForm>(
    key: K,
    value: CustomerForm[K],
  ): void {
    setCustomerForm((previous) => ({ ...previous, [key]: value }));
  }

  function selectCustomer(customer: Customer): void {
    setCustomerEditingId(customer.id);
    setCustomerForm(customerFormFrom(customer));
    setCustomerError(null);
  }

  function startNewCustomer(): void {
    setCustomerEditingId(null);
    setCustomerForm(blankCustomerForm(bootstrap));
    setCustomerError(null);
  }

  function validateCustomer(): string | null {
    if (!customerForm.name.trim()) return "Customer / operator name is required.";
    if (customerForm.countryId == null) return "Country is required.";
    if (
      customerForm.verificationStatus === "VERIFIED" &&
      !customerForm.website.trim() &&
      !customerForm.sourceUrl.trim()
    ) {
      return "A VERIFIED record requires a website or source URL as evidence.";
    }
    return null;
  }

  async function handleCustomerSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (savingCustomer) return;
    const message = validateCustomer();
    if (message) {
      setCustomerError(message);
      return;
    }

    const payload: CustomerPayload = {
      name: customerForm.name.trim(),
      code: customerForm.code.trim() || null,
      country_id: customerForm.countryId as number,
      website: customerForm.website.trim() || null,
      source_url: customerForm.sourceUrl.trim() || null,
      verification_status: customerForm.verificationStatus,
      notes: customerForm.notes.trim() || null,
      is_active: customerForm.isActive,
    };

    const isNew = customerEditingId == null;
    setSavingCustomer(true);
    setCustomerError(null);
    try {
      const saved = isNew
        ? await api.createCustomer(payload)
        : await api.updateCustomer(customerEditingId, payload);
      setCustomers((previous) =>
        sortByName(
          isNew
            ? [...previous, saved]
            : previous.map((customer) =>
                customer.id === saved.id ? saved : customer,
              ),
        ),
      );
      setCustomerEditingId(saved.id);
      setCustomerForm(customerFormFrom(saved));
      onChanged();
      onToast(
        "success",
        isNew
          ? `Added ${saved.name} to customers / operators`
          : `Updated ${saved.name}`,
      );
    } catch (submitError) {
      setCustomerError(errorText(submitError));
    } finally {
      setSavingCustomer(false);
    }
  }

  async function toggleCustomerActive(customer: Customer) {
    if (savingCustomer) return;
    setSavingCustomer(true);
    setCustomerError(null);
    try {
      const saved = await api.updateCustomer(customer.id, {
        is_active: !customer.is_active,
      });
      setCustomers((previous) =>
        sortByName(
          previous.map((item) => (item.id === saved.id ? saved : item)),
        ),
      );
      if (customerEditingId === saved.id) {
        setCustomerForm((previous) => ({
          ...previous,
          isActive: saved.is_active,
        }));
      }
      onChanged();
      onToast(
        "success",
        `${saved.name} ${saved.is_active ? "activated" : "deactivated"}`,
      );
    } catch (toggleError) {
      setCustomerError(errorText(toggleError));
    } finally {
      setSavingCustomer(false);
    }
  }

  // -------------------------------------------------------------------------
  // Rigs
  // -------------------------------------------------------------------------

  function setRigField<K extends keyof RigForm>(
    key: K,
    value: RigForm[K],
  ): void {
    setRigForm((previous) => ({ ...previous, [key]: value }));
  }

  function selectRig(rig: Rig): void {
    setRigEditingId(rig.id);
    setRigForm(rigFormFrom(rig));
    setRigError(null);
  }

  function startNewRig(): void {
    setRigEditingId(null);
    setRigForm(blankRigForm(bootstrap));
    setRigError(null);
  }

  function changeRigCountry(countryId: number | null): void {
    setRigForm((previous) => {
      const current = customers.find(
        (customer) => customer.id === previous.customerId,
      );
      return {
        ...previous,
        countryId,
        customerId:
          current && current.country_id === countryId ? current.id : null,
      };
    });
  }

  function changeRigOwner(ownerId: number | null): void {
    const owner = rigOwners.find((item) => item.id === ownerId) ?? null;
    setRigForm((previous) => {
      const previousOwner =
        rigOwners.find((item) => item.id === previous.rigOwnerId) ?? null;
      const shouldSyncContractor =
        owner != null &&
        (!previous.contractor.trim() ||
          previous.contractor.trim() === previousOwner?.name);
      return {
        ...previous,
        rigOwnerId: ownerId,
        contractor: shouldSyncContractor ? owner.name : previous.contractor,
      };
    });
  }

  function validateRig(): string | null {
    if (!rigForm.name.trim()) return "Rig name is required.";
    if (rigForm.countryId == null) return "Country is required.";
    if (
      rigForm.verificationStatus === "VERIFIED" &&
      !rigForm.website.trim() &&
      !rigForm.sourceUrl.trim()
    ) {
      return "A VERIFIED record requires a website or source URL as evidence.";
    }
    if (rigForm.waterDepthFt.trim()) {
      const depth = Number(rigForm.waterDepthFt);
      if (!Number.isInteger(depth) || depth < 0 || depth > 20000) {
        return "Water depth must be a whole number between 0 and 20,000 ft.";
      }
    }
    return null;
  }

  async function handleRigSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (savingRig) return;
    const message = validateRig();
    if (message) {
      setRigError(message);
      return;
    }

    const depthText = rigForm.waterDepthFt.trim();
    const payload: RigPayload = {
      name: rigForm.name.trim(),
      code: rigForm.code.trim() || null,
      country_id: rigForm.countryId as number,
      customer_id: rigForm.customerId,
      rig_owner_id: rigForm.rigOwnerId,
      contractor: rigForm.contractor.trim() || null,
      rig_type: rigForm.rigType.trim() || null,
      location: rigForm.location.trim() || null,
      water_depth_ft: depthText === "" ? null : Number(depthText),
      website: rigForm.website.trim() || null,
      source_url: rigForm.sourceUrl.trim() || null,
      verification_status: rigForm.verificationStatus,
      notes: rigForm.notes.trim() || null,
      is_active: rigForm.isActive,
    };

    const isNew = rigEditingId == null;
    setSavingRig(true);
    setRigError(null);
    try {
      const saved = isNew
        ? await api.createRig(payload)
        : await api.updateRig(rigEditingId, payload);
      setRigs((previous) =>
        sortByName(
          isNew
            ? [...previous, saved]
            : previous.map((rig) => (rig.id === saved.id ? saved : rig)),
        ),
      );
      setRigEditingId(saved.id);
      setRigForm(rigFormFrom(saved));
      onChanged();
      onToast(
        "success",
        isNew ? `Added ${saved.name} to rigs` : `Updated ${saved.name}`,
      );
    } catch (submitError) {
      setRigError(errorText(submitError));
    } finally {
      setSavingRig(false);
    }
  }

  async function toggleRigActive(rig: Rig) {
    if (savingRig) return;
    setSavingRig(true);
    setRigError(null);
    try {
      const saved = await api.updateRig(rig.id, {
        is_active: !rig.is_active,
      });
      setRigs((previous) =>
        sortByName(previous.map((item) => (item.id === saved.id ? saved : item))),
      );
      if (rigEditingId === saved.id) {
        setRigForm((previous) => ({ ...previous, isActive: saved.is_active }));
      }
      onChanged();
      onToast(
        "success",
        `${saved.name} ${saved.is_active ? "activated" : "deactivated"}`,
      );
    } catch (toggleError) {
      setRigError(errorText(toggleError));
    } finally {
      setSavingRig(false);
    }
  }

  // -------------------------------------------------------------------------
  // Projects
  // -------------------------------------------------------------------------

  function setProjectField<K extends keyof ProjectForm>(
    key: K,
    value: ProjectForm[K],
  ): void {
    setProjectForm((previous) => ({ ...previous, [key]: value }));
  }

  function selectProject(project: Project): void {
    setProjectEditingId(project.id);
    setProjectForm(projectFormFrom(project));
    setProjectError(null);
  }

  function startNewProject(): void {
    setProjectEditingId(null);
    setProjectForm(blankProjectForm(rigs));
    setProjectError(null);
  }

  function changeProjectRig(rigId: number | null): void {
    const rig = rigs.find((item) => item.id === rigId) ?? null;
    setProjectForm((previous) => {
      let customerId = rig?.customer_id ?? null;
      if (rig && customerId == null) {
        const current = customers.find(
          (customer) => customer.id === previous.customerId,
        );
        customerId =
          current && current.country_id === rig.country_id ? current.id : null;
      }
      return { ...previous, rigId, customerId };
    });
  }

  function validateProject(): string | null {
    if (!projectForm.name.trim()) return "Project name is required.";
    if (projectForm.rigId == null) return "Drilling rig is required.";
    if (projectForm.customerId == null) {
      return "Customer / operator is required.";
    }
    return null;
  }

  async function handleProjectSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (savingProject) return;
    const message = validateProject();
    if (message) {
      setProjectError(message);
      return;
    }

    const payload: ProjectPayload = {
      name: projectForm.name.trim(),
      code: projectForm.code.trim() || null,
      rig_id: projectForm.rigId as number,
      customer_id: projectForm.customerId as number,
      description: projectForm.description.trim() || null,
      is_active: projectForm.isActive,
    };

    const isNew = projectEditingId == null;
    setSavingProject(true);
    setProjectError(null);
    try {
      const saved = isNew
        ? await api.createProject(payload)
        : await api.updateProject(projectEditingId, payload);
      setProjects((previous) =>
        sortByName(
          isNew
            ? [...previous, saved]
            : previous.map((project) =>
                project.id === saved.id ? saved : project,
              ),
        ),
      );
      setProjectEditingId(saved.id);
      setProjectForm(projectFormFrom(saved));
      onChanged();
      onToast(
        "success",
        isNew ? `Added ${saved.name} to projects` : `Updated ${saved.name}`,
      );
    } catch (submitError) {
      setProjectError(errorText(submitError));
    } finally {
      setSavingProject(false);
    }
  }

  async function toggleProjectActive(project: Project) {
    if (savingProject) return;
    setSavingProject(true);
    setProjectError(null);
    try {
      const saved = await api.updateProject(project.id, {
        is_active: !project.is_active,
      });
      setProjects((previous) =>
        sortByName(
          previous.map((item) => (item.id === saved.id ? saved : item)),
        ),
      );
      if (projectEditingId === saved.id) {
        setProjectForm((previous) => ({
          ...previous,
          isActive: saved.is_active,
        }));
      }
      onChanged();
      onToast(
        "success",
        `${saved.name} ${saved.is_active ? "activated" : "deactivated"}`,
      );
    } catch (toggleError) {
      setProjectError(errorText(toggleError));
    } finally {
      setSavingProject(false);
    }
  }

  const activeSaving =
    tab === "customers"
      ? savingCustomer
      : tab === "rigs"
        ? savingRig
        : savingProject;
  const activeFormId =
    tab === "customers"
      ? "customer-directory-form"
      : tab === "rigs"
        ? "rig-directory-form"
        : "project-directory-form";
  const activeEditingId =
    tab === "customers"
      ? customerEditingId
      : tab === "rigs"
        ? rigEditingId
        : projectEditingId;
  const activeEntityLabel =
    tab === "customers" ? "customer" : tab === "rigs" ? "rig" : "project";

  return (
    <Modal
      open={open}
      onClose={onClose}
      wide
      eyebrow="Master data"
      title="Customers, rigs & projects"
      description="Maintain the linked drilling hierarchy. Duplicate names and codes are rejected, records are deactivated rather than deleted, and relationship-breaking edits are blocked."
      footer={
        <>
          <span className="field-hint directory-footnote">
            Records are never deleted from master data. Use Deactivate to retire
            a record.
          </span>
          <div className="modal-foot-actions">
            <button
              type="button"
              className="button button-subtle"
              onClick={onClose}
              disabled={activeSaving}
            >
              Close
            </button>
            <button
              type="submit"
              form={activeFormId}
              className="button button-primary"
              disabled={activeSaving}
            >
              {activeSaving
                ? "Saving…"
                : activeEditingId == null
                  ? `Add ${activeEntityLabel}`
                  : `Save ${activeEntityLabel}`}
            </button>
          </div>
        </>
      }
    >
      <div
        className="directory-tabs"
        role="tablist"
        aria-label="Master data directories"
      >
        <button
          type="button"
          role="tab"
          id="master-tab-customers"
          aria-selected={tab === "customers"}
          aria-controls="master-panel-customers"
          className={`directory-tab ${tab === "customers" ? "active" : ""}`}
          onClick={() => setTab("customers")}
        >
          Customers / operators
          <span className="directory-tab-count">{customers.length}</span>
        </button>
        <button
          type="button"
          role="tab"
          id="master-tab-rigs"
          aria-selected={tab === "rigs"}
          aria-controls="master-panel-rigs"
          className={`directory-tab ${tab === "rigs" ? "active" : ""}`}
          onClick={() => setTab("rigs")}
        >
          Rigs
          <span className="directory-tab-count">{rigs.length}</span>
        </button>
        <button
          type="button"
          role="tab"
          id="master-tab-projects"
          aria-selected={tab === "projects"}
          aria-controls="master-panel-projects"
          className={`directory-tab ${tab === "projects" ? "active" : ""}`}
          onClick={() => setTab("projects")}
        >
          Projects
          <span className="directory-tab-count">{projects.length}</span>
        </button>
      </div>

      {tab === "customers" && (
        <div
          id="master-panel-customers"
          role="tabpanel"
          aria-labelledby="master-tab-customers"
          className="company-manager"
        >
          <aside className="company-list-panel">
            <button
              type="button"
              className="button button-subtle company-add"
              onClick={startNewCustomer}
            >
              <PlusIcon width={15} height={15} />
              Add customer / operator
            </button>
            <div className="company-list">
              {customers.map((customer) => (
                <button
                  key={customer.id}
                  type="button"
                  className={`company-list-item ${
                    customer.id === customerEditingId ? "selected" : ""
                  }`}
                  onClick={() => selectCustomer(customer)}
                >
                  <span className="company-swatch directory-swatch" aria-hidden="true">
                    {(customer.name.trim()[0] ?? "?").toUpperCase()}
                  </span>
                  <span className="company-list-copy">
                    <strong>{customer.name}</strong>
                    <span>
                      {customer.code} · {countryName(customer.country_id)} ·{" "}
                      {
                        rigs.filter((rig) => rig.customer_id === customer.id)
                          .length
                      }{" "}
                      rig
                      {rigs.filter((rig) => rig.customer_id === customer.id)
                        .length === 1
                        ? ""
                        : "s"}
                    </span>
                  </span>
                  {!customer.is_active && (
                    <span className="mini-tag">Inactive</span>
                  )}
                </button>
              ))}
              {customers.length === 0 && (
                <p className="field-hint">
                  No customers yet. Add the first customer or operator.
                </p>
              )}
            </div>
          </aside>

          <div className="company-editor">
            <div className="company-editor-head">
              <div className="company-editor-head-copy">
                <span className="eyebrow">
                  {customerEditingId == null
                    ? "New customer / operator"
                    : `Customer #${customerEditingId}`}
                </span>
                <div className="directory-editor-title-row">
                  <h3>{customerForm.name.trim() || "Untitled customer"}</h3>
                  {selectedCustomer && (
                    <button
                      type="button"
                      className="button button-subtle directory-status-action"
                      onClick={() => void toggleCustomerActive(selectedCustomer)}
                      disabled={savingCustomer}
                    >
                      {selectedCustomer.is_active ? "Deactivate" : "Activate"}
                    </button>
                  )}
                </div>
                <p>
                  {selectedCustomer
                    ? `${countryName(selectedCustomer.country_id)} · ${
                        selectedCustomer.is_active ? "Active" : "Inactive"
                      } · Last verified ${formatVerified(
                        selectedCustomer.last_verified_at,
                      )}`
                    : "Not saved yet. Add the customer or operator below."}
                </p>
              </div>
            </div>

            {customerError && (
              <div className="form-alert" role="alert">
                <AlertIcon width={17} height={17} />
                <span>{customerError}</span>
              </div>
            )}

            <form
              id="customer-directory-form"
              className="form"
              onSubmit={handleCustomerSubmit}
              noValidate
            >
              <div className="form-grid">
                <label className="field">
                  <span>Customer / operator name</span>
                  <input
                    type="text"
                    value={customerForm.name}
                    maxLength={160}
                    placeholder="e.g. Woodside Energy"
                    onChange={(event) =>
                      setCustomerField("name", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>
                    Code <em>optional · generated if blank</em>
                  </span>
                  <input
                    type="text"
                    value={customerForm.code}
                    maxLength={32}
                    placeholder="e.g. WDS"
                    onChange={(event) =>
                      setCustomerField("code", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>Country</span>
                  <select
                    value={customerForm.countryId ?? ""}
                    onChange={(event) =>
                      setCustomerField(
                        "countryId",
                        event.target.value ? Number(event.target.value) : null,
                      )
                    }
                  >
                    <option value="">Select country</option>
                    {countries.map((country) => (
                      <option key={country.id} value={country.id}>
                        {country.name}
                      </option>
                    ))}
                  </select>
                </label>
                <EvidenceFields
                  form={customerForm}
                  onChange={(field, value) => {
                    if (field === "verificationStatus") {
                      setCustomerField(
                        "verificationStatus",
                        value as VerificationStatus,
                      );
                    } else {
                      setCustomerField(field, value);
                    }
                  }}
                />
              </div>

              <ActiveToggle
                checked={customerForm.isActive}
                onChange={(checked) => setCustomerField("isActive", checked)}
                title="Active in customers / operators"
                description="Inactive customers remain attached to existing rigs, projects and activities but are marked as retired in selectors."
              />

              <p className="company-danger-hint">
                Country can only be changed while this customer has no linked
                rigs, projects or activities. Existing links are never deleted
                or overwritten from this directory.
              </p>
            </form>
          </div>
        </div>
      )}

      {tab === "rigs" && (
        <div
          id="master-panel-rigs"
          role="tabpanel"
          aria-labelledby="master-tab-rigs"
          className="company-manager"
        >
          <aside className="company-list-panel">
            <button
              type="button"
              className="button button-subtle company-add"
              onClick={startNewRig}
            >
              <PlusIcon width={15} height={15} />
              Add drilling rig
            </button>
            <div className="company-list">
              {rigs.map((rig) => (
                <button
                  key={rig.id}
                  type="button"
                  className={`company-list-item ${
                    rig.id === rigEditingId ? "selected" : ""
                  }`}
                  onClick={() => selectRig(rig)}
                >
                  <span className="company-swatch directory-swatch" aria-hidden="true">
                    {(rig.name.trim()[0] ?? "?").toUpperCase()}
                  </span>
                  <span className="company-list-copy">
                    <strong>{rig.name}</strong>
                    <span>
                      {rig.code} · {countryName(rig.country_id)} ·{" "}
                      {rig.rig_owner?.name ??
                        rig.contractor ??
                        "Owner not recorded"}
                    </span>
                  </span>
                  {!rig.is_active && <span className="mini-tag">Inactive</span>}
                </button>
              ))}
              {rigs.length === 0 && (
                <p className="field-hint">
                  No rigs yet. Add a drilling rig and link it to a country.
                </p>
              )}
            </div>
          </aside>

          <div className="company-editor">
            <div className="company-editor-head">
              <div className="company-editor-head-copy">
                <span className="eyebrow">
                  {rigEditingId == null ? "New drilling rig" : `Rig #${rigEditingId}`}
                </span>
                <div className="directory-editor-title-row">
                  <h3>{rigForm.name.trim() || "Untitled rig"}</h3>
                  {selectedRig && (
                    <button
                      type="button"
                      className="button button-subtle directory-status-action"
                      onClick={() => void toggleRigActive(selectedRig)}
                      disabled={savingRig}
                    >
                      {selectedRig.is_active ? "Deactivate" : "Activate"}
                    </button>
                  )}
                </div>
                <p>
                  {selectedRig
                    ? `${countryName(selectedRig.country_id)} · ${
                        selectedRig.is_active ? "Active" : "Inactive"
                      } · Last verified ${formatVerified(
                        selectedRig.last_verified_at,
                      )}`
                    : "Not saved yet. Add the rig below."}
                </p>
              </div>
            </div>

            {rigError && (
              <div className="form-alert" role="alert">
                <AlertIcon width={17} height={17} />
                <span>{rigError}</span>
              </div>
            )}

            <form
              id="rig-directory-form"
              className="form"
              onSubmit={handleRigSubmit}
              noValidate
            >
              <div className="form-grid">
                <label className="field">
                  <span>Rig name</span>
                  <input
                    type="text"
                    value={rigForm.name}
                    maxLength={160}
                    placeholder="e.g. Noble Deliverer"
                    onChange={(event) =>
                      setRigField("name", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>
                    Code <em>optional · generated if blank</em>
                  </span>
                  <input
                    type="text"
                    value={rigForm.code}
                    maxLength={48}
                    placeholder="e.g. NDL"
                    onChange={(event) =>
                      setRigField("code", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>Country</span>
                  <select
                    value={rigForm.countryId ?? ""}
                    onChange={(event) =>
                      changeRigCountry(
                        event.target.value ? Number(event.target.value) : null,
                      )
                    }
                  >
                    <option value="">Select country</option>
                    {countries.map((country) => (
                      <option key={country.id} value={country.id}>
                        {country.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>
                    Customer / operator <em>optional</em>
                  </span>
                  <select
                    value={rigForm.customerId ?? ""}
                    onChange={(event) =>
                      setRigField(
                        "customerId",
                        event.target.value ? Number(event.target.value) : null,
                      )
                    }
                  >
                    <option value="">Unassigned</option>
                    {rigCustomerOptions.map((customer) => (
                      <option key={customer.id} value={customer.id}>
                        {customer.name}
                        {customer.is_active ? "" : " (inactive)"}
                      </option>
                    ))}
                  </select>
                  <span className="field-hint">
                    Filtered to customers in the selected country.
                  </span>
                </label>
                <label className="field">
                  <span>Rig owner / drilling contractor</span>
                  <select
                    value={rigForm.rigOwnerId ?? ""}
                    onChange={(event) =>
                      changeRigOwner(
                        event.target.value ? Number(event.target.value) : null,
                      )
                    }
                  >
                    <option value="">Unknown / not recorded</option>
                    {rigOwners.map((owner) => (
                      <option key={owner.id} value={owner.id}>
                        {owner.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>Contractor label</span>
                  <input
                    type="text"
                    value={rigForm.contractor}
                    maxLength={160}
                    placeholder="e.g. Noble Drilling"
                    onChange={(event) =>
                      setRigField("contractor", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>Rig type</span>
                  <input
                    type="text"
                    value={rigForm.rigType}
                    maxLength={80}
                    placeholder="e.g. Jack-up, Land, Drillship"
                    onChange={(event) =>
                      setRigField("rigType", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>
                    Water depth (ft) <em>optional</em>
                  </span>
                  <input
                    type="number"
                    min={0}
                    max={20000}
                    step={1}
                    value={rigForm.waterDepthFt}
                    placeholder="e.g. 300"
                    onChange={(event) =>
                      setRigField("waterDepthFt", event.target.value)
                    }
                  />
                </label>
                <label className="field field-span-2">
                  <span>Location</span>
                  <input
                    type="text"
                    value={rigForm.location}
                    maxLength={200}
                    placeholder="e.g. Offshore Western Australia"
                    onChange={(event) =>
                      setRigField("location", event.target.value)
                    }
                  />
                </label>
                <EvidenceFields
                  form={rigForm}
                  onChange={(field, value) => {
                    if (field === "verificationStatus") {
                      setRigField(
                        "verificationStatus",
                        value as VerificationStatus,
                      );
                    } else {
                      setRigField(field, value);
                    }
                  }}
                />
              </div>

              <ActiveToggle
                checked={rigForm.isActive}
                onChange={(checked) => setRigField("isActive", checked)}
                title="Active in rigs directory"
                description="Inactive rigs stay linked to historical projects and activities but are marked as retired in selectors."
              />

              <p className="company-danger-hint">
                Country and customer can only be changed while this rig has no
                linked projects or activities. Existing project and activity
                links are preserved.
              </p>
            </form>
          </div>
        </div>
      )}

      {tab === "projects" && (
        <div
          id="master-panel-projects"
          role="tabpanel"
          aria-labelledby="master-tab-projects"
          className="company-manager"
        >
          <aside className="company-list-panel">
            <button
              type="button"
              className="button button-subtle company-add"
              onClick={startNewProject}
            >
              <PlusIcon width={15} height={15} />
              Add project
            </button>
            <div className="company-list">
              {projects.map((project) => (
                <button
                  key={project.id}
                  type="button"
                  className={`company-list-item ${
                    project.id === projectEditingId ? "selected" : ""
                  }`}
                  onClick={() => selectProject(project)}
                >
                  <span className="company-swatch directory-swatch" aria-hidden="true">
                    {(project.name.trim()[0] ?? "?").toUpperCase()}
                  </span>
                  <span className="company-list-copy">
                    <strong>{project.name}</strong>
                    <span>
                      {project.code} ·{" "}
                      {rigName(project.rig_id) ?? "Rig not found"}
                    </span>
                  </span>
                  {!project.is_active && (
                    <span className="mini-tag">Inactive</span>
                  )}
                </button>
              ))}
              {projects.length === 0 && (
                <p className="field-hint">
                  No projects yet. Add a project for a rig and customer.
                </p>
              )}
            </div>
          </aside>

          <div className="company-editor">
            <div className="company-editor-head">
              <div className="company-editor-head-copy">
                <span className="eyebrow">
                  {projectEditingId == null
                    ? "New project"
                    : `Project #${projectEditingId}`}
                </span>
                <div className="directory-editor-title-row">
                  <h3>{projectForm.name.trim() || "Untitled project"}</h3>
                  {selectedProject && (
                    <button
                      type="button"
                      className="button button-subtle directory-status-action"
                      onClick={() => void toggleProjectActive(selectedProject)}
                      disabled={savingProject}
                    >
                      {selectedProject.is_active ? "Deactivate" : "Activate"}
                    </button>
                  )}
                </div>
                <p>
                  {selectedProject
                    ? `${rigName(selectedProject.rig_id) ?? "Rig not found"} · ${
                        customerName(selectedProject.customer_id) ??
                        "Customer not found"
                      } · ${selectedProject.is_active ? "Active" : "Inactive"}`
                    : "Not saved yet. Link the project to a rig and customer below."}
                </p>
              </div>
            </div>

            {projectError && (
              <div className="form-alert" role="alert">
                <AlertIcon width={17} height={17} />
                <span>{projectError}</span>
              </div>
            )}

            <form
              id="project-directory-form"
              className="form"
              onSubmit={handleProjectSubmit}
              noValidate
            >
              <div className="form-grid">
                <label className="field">
                  <span>Project name</span>
                  <input
                    type="text"
                    value={projectForm.name}
                    maxLength={200}
                    placeholder="e.g. Patchawarra appraisal"
                    onChange={(event) =>
                      setProjectField("name", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>
                    Code <em>optional · generated if blank</em>
                  </span>
                  <input
                    type="text"
                    value={projectForm.code}
                    maxLength={48}
                    placeholder="e.g. PAT-APP"
                    onChange={(event) =>
                      setProjectField("code", event.target.value)
                    }
                  />
                </label>
                <label className="field">
                  <span>Drilling rig</span>
                  <select
                    value={projectForm.rigId ?? ""}
                    onChange={(event) =>
                      changeProjectRig(
                        event.target.value ? Number(event.target.value) : null,
                      )
                    }
                  >
                    <option value="">Select rig</option>
                    {rigs.map((rig) => (
                      <option key={rig.id} value={rig.id}>
                        {rig.name}
                        {rig.is_active ? "" : " (inactive)"} ·{" "}
                        {countryName(rig.country_id)}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>Customer / operator</span>
                  <select
                    value={projectForm.customerId ?? ""}
                    disabled={!projectRig}
                    onChange={(event) =>
                      setProjectField(
                        "customerId",
                        event.target.value ? Number(event.target.value) : null,
                      )
                    }
                  >
                    <option value="">
                      {projectRig ? "Select customer" : "Select a rig first"}
                    </option>
                    {projectCustomerOptions.map((customer) => (
                      <option key={customer.id} value={customer.id}>
                        {customer.name}
                        {customer.is_active ? "" : " (inactive)"}
                      </option>
                    ))}
                  </select>
                  <span className="field-hint">
                    {projectRig?.customer_id != null
                      ? "Matched to the rig's linked customer."
                      : "Filtered to customers in the rig's country."}
                  </span>
                </label>
                <label className="field field-span-2">
                  <span>
                    Description <em>optional</em>
                  </span>
                  <textarea
                    rows={4}
                    value={projectForm.description}
                    maxLength={2000}
                    placeholder="Scope, campaign context or planning notes…"
                    onChange={(event) =>
                      setProjectField("description", event.target.value)
                    }
                  />
                </label>
              </div>

              <ActiveToggle
                checked={projectForm.isActive}
                onChange={(checked) => setProjectField("isActive", checked)}
                title="Active in projects directory"
                description="Inactive projects remain visible on existing activity windows but are marked as retired in selectors."
              />

              <p className="company-danger-hint">
                Rig and customer can only be changed while this project has no
                activity windows. A project customer must match the rig's linked
                customer (when set) and belong to the rig's country.
              </p>
            </form>
          </div>
        </div>
      )}
    </Modal>
  );
}
