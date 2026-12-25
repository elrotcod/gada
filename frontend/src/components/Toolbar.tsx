import type {
  ActivityFilters,
  ActivityStatus,
  Bootstrap,
  GanttMode,
  Selection,
  ViewMode,
} from "../types";
import {
  CalendarIcon,
  ChevronsIcon,
  ResetIcon,
  SearchIcon,
  SlidersIcon,
  ZoomInIcon,
  ZoomOutIcon,
} from "./icons";
import {
  isPlaceholderServiceCompany,
  isPlaceholderServiceType,
} from "../placeholders";

interface ToolbarProps {
  bootstrap: Bootstrap;
  selection: Selection;
  filters: ActivityFilters;
  searchInput: string;
  activityCount: number;
  loading: boolean;
  view: ViewMode;
  zoom: number;
  ganttMode: GanttMode;
  onSearchChange: (value: string) => void;
  onFiltersChange: (filters: ActivityFilters) => void;
  onViewChange: (view: ViewMode) => void;
  onGanttModeChange: (mode: GanttMode) => void;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onZoomReset: () => void;
}

const GANTT_MODE_OPTIONS: {
  value: GanttMode;
  label: string;
  short: string;
}[] = [
  { value: "service_company", label: "By Service Company", short: "Company" },
  { value: "clients", label: "By Clients", short: "Clients" },
  { value: "rigs", label: "By Rigs", short: "Rigs" },
  { value: "country", label: "By Country", short: "Country" },
];

const VIEW_OPTIONS: { value: ViewMode; label: string; short: string }[] = [
  { value: "week", label: "Week", short: "W" },
  { value: "month", label: "Month", short: "M" },
  { value: "quarter", label: "Quarter", short: "Q" },
  { value: "year", label: "Year", short: "Y" },
];

export function Toolbar({
  bootstrap,
  selection,
  filters,
  searchInput,
  activityCount,
  loading,
  view,
  zoom,
  ganttMode,
  onSearchChange,
  onFiltersChange,
  onViewChange,
  onGanttModeChange,
  onZoomIn,
  onZoomOut,
  onZoomReset,
}: ToolbarProps) {
  const hasFilters =
    Boolean(filters.q) ||
    Boolean(filters.status) ||
    filters.companyId != null ||
    filters.serviceTypeId != null;

  const clearFilters = () => {
    onSearchChange("");
    onFiltersChange({
      q: "",
      status: "",
      companyId: null,
      serviceTypeId: null,
    });
  };

  const groupedTypes = bootstrap.service_groups
    .map((group) => ({
      group,
      types: bootstrap.service_types.filter(
        (type) => type.group === group.value && type.is_active,
      ),
    }))
    .filter((entry) => entry.types.length > 0);

  return (
    <section className="toolbar" aria-label="Gantt controls">
      <div className="toolbar-head">
        <div className="toolbar-title">
          <div className="breadcrumb">
            {selection.path.map((part, index) => (
              <span key={`${part}-${index}`}>
                {index > 0 && <span className="breadcrumb-sep">/</span>}
                {part}
              </span>
            ))}
          </div>
          <h1>{selection.level === "all" ? "Global activity plan" : selection.label}</h1>
          <p className="toolbar-meta">
            <CalendarIcon width={14} height={14} />
            {activityCount} activity window{activityCount === 1 ? "" : "s"}
            {loading && <span className="inline-loader" aria-label="Loading" />}
          </p>
        </div>

        <div className="toolbar-actions">
          <div className="segmented" role="group" aria-label="Timeline scale">
            {VIEW_OPTIONS.map((option) => (
              <button
                key={option.value}
                type="button"
                className={view === option.value ? "active" : ""}
                onClick={() => onViewChange(option.value)}
                title={`${option.label} view`}
              >
                <span className="view-full">{option.label}</span>
                <span className="view-short">{option.short}</span>
              </button>
            ))}
          </div>
          <div className="zoom-control" role="group" aria-label="Zoom">
            <button type="button" onClick={onZoomOut} aria-label="Zoom out">
              <ZoomOutIcon width={16} height={16} />
            </button>
            <button
              type="button"
              className="zoom-value"
              onClick={onZoomReset}
              title="Reset zoom"
            >
              <ResetIcon width={13} height={13} />
              {Math.round(zoom * 100)}%
            </button>
            <button type="button" onClick={onZoomIn} aria-label="Zoom in">
              <ZoomInIcon width={16} height={16} />
            </button>
          </div>
        </div>
      </div>

      <div className="gantt-mode-row">
        <span className="gantt-mode-label">Group Gantt by</span>
        <div
          className="segmented gantt-mode-switch"
          role="group"
          aria-label="Gantt grouping"
        >
          {GANTT_MODE_OPTIONS.map((option) => (
            <button
              key={option.value}
              type="button"
              className={ganttMode === option.value ? "active" : ""}
              aria-pressed={ganttMode === option.value}
              onClick={() => onGanttModeChange(option.value)}
              title={`${option.label} view`}
            >
              <span className="view-full">{option.label}</span>
              <span className="view-short">{option.short}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="filter-row">
        <label className="search-field">
          <SearchIcon width={17} height={17} />
          <input
            type="search"
            value={searchInput}
            placeholder="Search activity, rig, project, customer, company…"
            onChange={(event) => onSearchChange(event.target.value)}
            aria-label="Search activity windows"
          />
        </label>

        <label className="filter-field">
          <SlidersIcon width={15} height={15} />
          <select
            value={filters.status}
            onChange={(event) =>
              onFiltersChange({
                ...filters,
                status: event.target.value as ActivityStatus | "",
              })
            }
            aria-label="Filter by GADA status"
          >
            <option value="">All statuses</option>
            {bootstrap.activity_statuses.map((status) => (
              <option key={status.value} value={status.value}>
                {status.label}
              </option>
            ))}
          </select>
        </label>

        <label className="filter-field">
          <select
            value={filters.companyId ?? ""}
            onChange={(event) =>
              onFiltersChange({
                ...filters,
                companyId: event.target.value
                  ? Number(event.target.value)
                  : null,
              })
            }
            aria-label="Filter by service company"
          >
            <option value="">All companies</option>
            {bootstrap.companies.map((company) => (
              <option key={company.id} value={company.id}>
                {company.name}
                {isPlaceholderServiceCompany(company) ? " (placeholder)" : ""}
                {company.is_active ? "" : " (inactive)"}
              </option>
            ))}
          </select>
        </label>

        <label className="filter-field">
          <select
            value={filters.serviceTypeId ?? ""}
            onChange={(event) =>
              onFiltersChange({
                ...filters,
                serviceTypeId: event.target.value
                  ? Number(event.target.value)
                  : null,
              })
            }
            aria-label="Filter by service type"
          >
            <option value="">All service types</option>
            {groupedTypes.map((entry) => (
              <optgroup
                key={entry.group.value}
                label={entry.group.label.split(" — ")[0]}
              >
                {entry.types.map((type) => (
                  <option key={type.id} value={type.id}>
                    {type.name}
                    {isPlaceholderServiceType(type) ? " (placeholder)" : ""}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </label>

        {hasFilters && (
          <button
            type="button"
            className="button button-subtle clear-filters"
            onClick={clearFilters}
            title="Clear all filters"
          >
            <ChevronsIcon width={14} height={14} />
            Clear
          </button>
        )}
      </div>
    </section>
  );
}
