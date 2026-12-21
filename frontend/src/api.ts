import type {
  Activity,
  ActivityFilters,
  ActivityPayload,
  Bootstrap,
  Company,
  CompanyPayload,
  Customer,
  CustomerPayload,
  Override,
  Project,
  ProjectPayload,
  Rig,
  RigOwner,
  RigOwnerPayload,
  RigPayload,
  Selection,
  ServiceType,
  ServiceTypePayload,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers ?? {}),
    },
    ...options,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) {
        detail = body.detail
          .map((item: { msg?: string }) => item.msg ?? "Validation error")
          .join("; ");
      }
    } catch {
      // Keep the HTTP fallback message.
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function activityQuery(selection: Selection, filters: ActivityFilters): string {
  const params = new URLSearchParams();
  if (selection.level !== "all" && selection.id != null) {
    const key =
      selection.level === "region"
        ? "region_id"
        : selection.level === "country"
          ? "country_id"
          : selection.level === "customer"
            ? "customer_id"
            : selection.level === "rig"
              ? "rig_id"
              : "project_id";
    params.set(key, String(selection.id));
  }
  if (filters.q.trim()) params.set("q", filters.q.trim());
  if (filters.status) params.set("status", filters.status);
  if (filters.companyId != null)
    params.set("company_id", String(filters.companyId));
  if (filters.serviceTypeId != null)
    params.set("service_type_id", String(filters.serviceTypeId));
  const query = params.toString();
  return query ? `?${query}` : "";
}

export const api = {
  bootstrap: () => request<Bootstrap>("/bootstrap"),

  activities: (
    selection: Selection,
    filters: ActivityFilters,
    signal?: AbortSignal,
  ) =>
    request<Activity[]>(`/activities${activityQuery(selection, filters)}`, {
      signal,
    }),

  createActivity: (payload: ActivityPayload) =>
    request<Activity>("/activities", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateActivity: (id: number, payload: Partial<ActivityPayload>) =>
    request<Activity>(`/activities/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteActivity: (id: number) =>
    request<void>(`/activities/${id}`, { method: "DELETE" }),

  overrides: (id: number) =>
    request<Override[]>(`/activities/${id}/overrides`),

  createCompany: (payload: CompanyPayload) =>
    request<Company>("/companies", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateCompany: (id: number, payload: Partial<CompanyPayload>) =>
    request<Company>(`/companies/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteCompany: (id: number) =>
    request<void>(`/companies/${id}`, { method: "DELETE" }),

  rigOwners: (params: { q?: string; countryId?: number | null } = {}) => {
    const search = new URLSearchParams();
    if (params.q?.trim()) search.set("q", params.q.trim());
    if (params.countryId != null)
      search.set("country_id", String(params.countryId));
    const query = search.toString();
    return request<RigOwner[]>(`/rig-owners${query ? `?${query}` : ""}`);
  },

  createRigOwner: (payload: RigOwnerPayload) =>
    request<RigOwner>("/rig-owners", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateRigOwner: (id: number, payload: Partial<RigOwnerPayload>) =>
    request<RigOwner>(`/rig-owners/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  customers: (params: { q?: string; countryId?: number | null } = {}) => {
    const search = new URLSearchParams();
    if (params.q?.trim()) search.set("q", params.q.trim());
    if (params.countryId != null)
      search.set("country_id", String(params.countryId));
    const query = search.toString();
    return request<Customer[]>(`/customers${query ? `?${query}` : ""}`);
  },

  createCustomer: (payload: CustomerPayload) =>
    request<Customer>("/customers", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateCustomer: (id: number, payload: Partial<CustomerPayload>) =>
    request<Customer>(`/customers/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  rigs: (
    params: {
      q?: string;
      countryId?: number | null;
      customerId?: number | null;
      rigOwnerId?: number | null;
    } = {},
  ) => {
    const search = new URLSearchParams();
    if (params.q?.trim()) search.set("q", params.q.trim());
    if (params.countryId != null)
      search.set("country_id", String(params.countryId));
    if (params.customerId != null)
      search.set("customer_id", String(params.customerId));
    if (params.rigOwnerId != null)
      search.set("rig_owner_id", String(params.rigOwnerId));
    const query = search.toString();
    return request<Rig[]>(`/rigs${query ? `?${query}` : ""}`);
  },

  createRig: (payload: RigPayload) =>
    request<Rig>("/rigs", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateRig: (id: number, payload: Partial<RigPayload>) =>
    request<Rig>(`/rigs/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  projects: (
    params: {
      q?: string;
      rigId?: number | null;
      customerId?: number | null;
    } = {},
  ) => {
    const search = new URLSearchParams();
    if (params.q?.trim()) search.set("q", params.q.trim());
    if (params.rigId != null) search.set("rig_id", String(params.rigId));
    if (params.customerId != null)
      search.set("customer_id", String(params.customerId));
    const query = search.toString();
    return request<Project[]>(`/projects${query ? `?${query}` : ""}`);
  },

  createProject: (payload: ProjectPayload) =>
    request<Project>("/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateProject: (id: number, payload: Partial<ProjectPayload>) =>
    request<Project>(`/projects/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  createServiceType: (payload: ServiceTypePayload) =>
    request<ServiceType>("/service-types", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
