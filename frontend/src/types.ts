export type ActivityStatus =
  | "CONFIRMED"
  | "PLANNED"
  | "PROPOSED"
  | "WATCHLIST";

export type SyncStatus =
  | "MANUAL"
  | "SYNCED"
  | "PENDING_REVIEW"
  | "OVERRIDDEN"
  | "CONFLICT"
  | "STALE"
  | "ERROR";

export type ServiceGroup = "ML" | "MWD" | "LWD" | "DD" | "OTHERS";

export type ViewMode = "week" | "month" | "quarter" | "year";

export type GanttMode = "service_company" | "clients" | "rigs" | "country";

export type VerificationStatus =
  | "VERIFIED"
  | "PARTIALLY_VERIFIED"
  | "UNVERIFIED";

export interface VerificationFields {
  website: string | null;
  source_url: string | null;
  verification_status: VerificationStatus;
  last_verified_at: string | null;
  notes: string | null;
}

export interface ServiceType {
  id: number;
  code: string;
  name: string;
  group: ServiceGroup;
  sort_order: number;
  is_active: boolean;
  source_url?: string | null;
  verification_status?: VerificationStatus;
  last_verified_at?: string | null;
}

export interface Company extends VerificationFields {
  id: number;
  code: string;
  name: string;
  color: string;
  accent_color: string;
  text_color: string;
  is_active: boolean;
  sort_order: number;
  hq_country_id?: number | null;
  service_types: ServiceType[];
  activity_count: number;
}

export interface SourceSystem {
  id: number;
  code: string;
  name: string;
  kind: string;
  description: string | null;
  base_url: string | null;
  auth_type: string | null;
  is_enabled: boolean;
}

export interface EntityRef {
  id: number;
  code: string;
  name: string;
}

export interface Region extends EntityRef {}
export interface Country extends EntityRef {
  region_id: number;
}
export interface Customer extends EntityRef, VerificationFields {
  country_id: number;
  is_active: boolean;
}
export interface RigOwner extends EntityRef, VerificationFields {
  country_id: number | null;
  is_active?: boolean;
}
export interface Rig extends EntityRef, VerificationFields {
  customer_id: number | null;
  country_id: number;
  rig_owner_id: number | null;
  rig_owner: RigOwner | null;
  contractor: string | null;
  rig_type: string | null;
  location: string | null;
  water_depth_ft: number | null;
  is_active: boolean;
}
export interface Project extends EntityRef {
  rig_id: number;
  customer_id: number;
  description: string | null;
  is_active: boolean;
}

export interface ActivityConflict {
  activity_id: number;
  gad_activity_id: string;
  title: string;
  start_date: string;
  end_date: string;
}

export interface Activity {
  id: number;
  gad_activity_id: string;
  title: string;
  region_id: number;
  country_id: number;
  customer_id: number | null;
  rig_id: number;
  project_id: number | null;
  service_company_id: number;
  start_date: string;
  end_date: string;
  status: ActivityStatus;
  notes: string | null;
  region: Region;
  country: Country;
  customer: Customer | null;
  rig: Rig;
  project: Project | null;
  service_company: Company;
  service_companies: Company[];
  service_types: ServiceType[];
  source_system: SourceSystem;
  external_source_id: string | null;
  source_status: string | null;
  source_confidence: number | null;
  source_url: string | null;
  source_version: string | null;
  source_observed_at: string | null;
  last_synced_at: string | null;
  source_removed_at: string | null;
  sync_status: SyncStatus;
  is_manually_verified: boolean;
  field_override_count: number;
  created_at: string;
  updated_at: string;
}

export interface TreeProject extends EntityRef {
  activity_count: number;
}
export interface TreeRig extends EntityRef {
  activity_count: number;
  projects: TreeProject[];
}
export interface TreeCustomer extends EntityRef {
  activity_count: number;
  rigs: TreeRig[];
}
export interface TreeCountry extends EntityRef {
  activity_count: number;
  customers: TreeCustomer[];
  unassigned_rigs: TreeRig[];
}
export interface TreeRegion extends EntityRef {
  activity_count: number;
  countries: TreeCountry[];
}

export interface Option {
  value: string;
  label: string;
}

export interface Bootstrap {
  regions: Region[];
  countries: Country[];
  customers: Customer[];
  rigs: Rig[];
  rig_owners: RigOwner[];
  projects: Project[];
  companies: Company[];
  service_types: ServiceType[];
  source_systems: SourceSystem[];
  hierarchy: { regions: TreeRegion[] };
  activity_statuses: Option[];
  sync_statuses: Option[];
  service_groups: Option[];
  server_date: string;
}

export type SelectionLevel =
  | "all"
  | "region"
  | "country"
  | "customer"
  | "rig"
  | "project";

export interface Selection {
  level: SelectionLevel;
  id: number | null;
  label: string;
  path: string[];
}

export interface ActivityFilters {
  q: string;
  status: ActivityStatus | "";
  companyId: number | null;
  serviceTypeId: number | null;
}

export interface ReportMonth {
  key: string;
  label: string;
}

export interface ReportCompanyLegendEntry {
  id: number;
  name: string;
  code: string;
  color: string;
  accent_color: string;
  is_active: boolean;
  count: number;
}

export interface ReportCompanyRole {
  id: number;
  name: string;
  code: string;
  role: string;
}

export interface ReportActivityRow {
  id: number;
  gad_activity_id: string;
  title: string;
  status: ActivityStatus;
  status_label: string;
  start_date: string;
  end_date: string;
  region: string;
  country: string;
  customer: string | null;
  customer_verification: string | null;
  rig: string;
  rig_id: number;
  rig_active: boolean;
  rig_verification: string;
  rig_owner: string | null;
  rig_owner_verification: string | null;
  rig_contractor: string | null;
  rig_type: string | null;
  rig_location: string | null;
  well: string;
  project: string | null;
  primary_company: string;
  primary_company_code: string;
  primary_company_verification: string;
  secondary_companies: string[];
  all_companies: string[];
  company_roles: ReportCompanyRole[];
  service_types: string[];
  source_system: string;
  source_system_code: string;
  external_source_id: string | null;
  source_status: string | null;
  source_confidence: number | null;
  source_url: string | null;
  sync_status: string;
  sync_status_label: string;
  is_manually_verified: boolean;
  last_synced_at: string | null;
  field_override_count: number;
  notes: string | null;
  role: string | null;
  group_key?: string;
  group_label?: string;
  group_color?: string;
  group_accent?: string;
}

export interface ReportGroup {
  key: string;
  label: string;
  meta: string;
  color: string;
  accent_color: string;
  is_inactive: boolean;
  bars: number;
  activity_count: number;
  activities: ReportActivityRow[];
}

export interface ReportTotals {
  activity_count: number;
  bar_count: number;
  group_count: number;
  status_counts: Record<string, number>;
  sync_counts: Record<string, number>;
  status_labels: Record<string, string>;
  sync_labels: Record<string, string>;
}

export interface ReportDataset {
  report_type: string;
  generated_at: string;
  report_date: string;
  group_by: GanttMode;
  group_by_label: string;
  period_start: string;
  period_end: string;
  months: ReportMonth[];
  filter_summary: string[];
  totals: ReportTotals;
  company_legend: ReportCompanyLegendEntry[];
  groups: ReportGroup[];
  activities: ReportActivityRow[];
  data_note: string;
}

export interface ActivityPayload {
  title?: string | null;
  region_id: number;
  country_id: number;
  customer_id: number | null;
  rig_id: number;
  project_id: number | null;
  service_company_id: number;
  service_company_ids: number[];
  service_type_ids: number[];
  start_date: string;
  end_date: string;
  status: ActivityStatus;
  notes?: string | null;
  source_system_code?: string;
  external_source_id?: string | null;
  source_status?: string | null;
  source_confidence?: number | null;
  source_url?: string | null;
  source_version?: string | null;
}

export interface Override {
  id: number;
  activity_id: number;
  field_name: string;
  source_value: unknown;
  override_value: unknown;
  overridden_by: string;
  overridden_at: string;
  note: string | null;
}

export interface CompanyPayload {
  name: string;
  code?: string;
  color: string;
  accent_color: string;
  text_color: string;
  service_type_ids: number[];
  is_active: boolean;
  sort_order?: number;
}

export interface MasterVerificationPayload {
  website?: string | null;
  source_url?: string | null;
  verification_status?: VerificationStatus;
  last_verified_at?: string | null;
  notes?: string | null;
}

export interface CustomerPayload extends MasterVerificationPayload {
  name: string;
  code?: string | null;
  country_id: number;
  is_active?: boolean;
}

export interface RigOwnerPayload extends MasterVerificationPayload {
  name: string;
  code?: string | null;
  country_id?: number | null;
  is_active?: boolean;
}

export interface ProjectPayload {
  name: string;
  code?: string | null;
  rig_id: number;
  customer_id: number;
  description?: string | null;
  is_active?: boolean;
}

export interface RigPayload extends MasterVerificationPayload {
  name: string;
  code?: string | null;
  country_id: number;
  customer_id?: number | null;
  rig_owner_id?: number | null;
  contractor?: string | null;
  rig_type?: string | null;
  location?: string | null;
  water_depth_ft?: number | null;
  is_active?: boolean;
}

export interface ServiceTypePayload {
  name: string;
  code?: string | null;
  group?: ServiceGroup;
  description?: string | null;
  sort_order?: number;
  is_active?: boolean;
  source_url?: string | null;
  verification_status?: VerificationStatus;
  last_verified_at?: string | null;
}
