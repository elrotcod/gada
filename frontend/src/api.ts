import type {
  Activity,
  ActivityConflict,
  ActivityFilters,
  ActivityPayload,
  Bootstrap,
  Company,
  CompanyPayload,
  Customer,
  CustomerPayload,
  GanttMode,
  Override,
  Project,
  ProjectPayload,
  ReportDataset,
  Rig,
  RigOwner,
  RigOwnerPayload,
  RigPayload,
  Selection,
  ServiceType,
  ServiceTypePayload,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export interface ApiErrorDetails {
  code?: string;
  rigId?: number;
  rigName?: string;
  conflicts?: ActivityConflict[];
}

export class ApiError extends Error {
  status: number;
  detail: string;
  code: string | null;
  rigId: number | null;
  rigName: string | null;
  conflicts: ActivityConflict[];

  constructor(
    status: number,
    detail: string,
    details: ApiErrorDetails = {},
  ) {
    super(detail);
    this.status = status;
    this.detail = detail;
    this.code = details.code ?? null;
    this.rigId = details.rigId ?? null;
    this.rigName = details.rigName ?? null;
    this.conflicts = details.conflicts ?? [];
  }
}

function parseConflicts(value: unknown): ActivityConflict[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item) => {
    if (item == null || typeof item !== "object") return [];
    const row = item as Record<string, unknown>;
    if (
      typeof row.activity_id !== "number" ||
      typeof row.gad_activity_id !== "string" ||
      typeof row.title !== "string" ||
      typeof row.start_date !== "string" ||
      typeof row.end_date !== "string"
    ) {
      return [];
    }
    return [
      {
        activity_id: row.activity_id,
        gad_activity_id: row.gad_activity_id,
        title: row.title,
        start_date: row.start_date,
        end_date: row.end_date,
      },
    ];
  });
}

async function parseError(response: Response): Promise<ApiError> {
  let detail = `Request failed (${response.status})`;
  const details: ApiErrorDetails = {};
  try {
    const body = (await response.json()) as Record<string, unknown>;
    if (typeof body.detail === "string") detail = body.detail;
    else if (Array.isArray(body.detail)) {
      detail = body.detail
        .map((item: { msg?: string }) => item?.msg ?? "Validation error")
        .join("; ");
    }
    if (typeof body.code === "string") details.code = body.code;
    if (typeof body.rig_id === "number") details.rigId = body.rig_id;
    if (typeof body.rig_name === "string") details.rigName = body.rig_name;
    details.conflicts = parseConflicts(body.conflicts);
  } catch {
    // Keep the HTTP fallback message.
  }
  return new ApiError(response.status, detail, details);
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

  if (!response.ok) throw await parseError(response);

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function applyActivityScope(
  params: URLSearchParams,
  selection: Selection,
  filters: ActivityFilters,
): void {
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
}

function activityQuery(selection: Selection, filters: ActivityFilters): string {
  const params = new URLSearchParams();
  applyActivityScope(params, selection, filters);
  const query = params.toString();
  return query ? `?${query}` : "";
}

export interface ReportRequestOptions {
  selection: Selection;
  filters: ActivityFilters;
  groupBy: GanttMode;
  start?: string;
  end?: string;
}

export type ReportFormat = "pdf" | "xlsx";

function reportQuery(options: ReportRequestOptions): string {
  const params = new URLSearchParams();
  applyActivityScope(params, options.selection, options.filters);
  params.set("group_by", options.groupBy);
  if (options.start?.trim()) params.set("start", options.start.trim());
  if (options.end?.trim()) params.set("end", options.end.trim());
  return params.toString();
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

  report: (
    options: ReportRequestOptions,
    signal?: AbortSignal,
  ) =>
    request<ReportDataset>(
      `/reports/activities?${reportQuery(options)}`,
      { signal },
    ),

  downloadReport: async (
    options: ReportRequestOptions,
    format: ReportFormat,
  ): Promise<{ blob: Blob; filename: string }> => {
    const params = new URLSearchParams(reportQuery(options));
    params.set("format", format);
    const response = await fetch(
      `${API_BASE}/reports/activities/export?${params.toString()}`,
    );
    if (!response.ok) throw await parseError(response);
    const blob = await response.blob();
    const disposition = response.headers.get("content-disposition") ?? "";
    const match =
      /filename="([^"]+)"/.exec(disposition) ??
      /filename=([^;]+)/.exec(disposition);
    const filename =
      match?.[1]?.trim() ??
      `GADA-Activity-Plan-${options.groupBy}.${format}`;
    return { blob, filename };
  },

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
