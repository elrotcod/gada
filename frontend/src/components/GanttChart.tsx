import {
  Fragment,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type {
  CSSProperties,
  KeyboardEvent as ReactKeyboardEvent,
  PointerEvent as ReactPointerEvent,
} from "react";
import type { Activity, Company, GanttMode, ViewMode } from "../types";
import {
  addDays,
  diffDays,
  formatDate,
  formatDateWithWeekday,
  parseISODate,
  shortRange,
  toISODate,
  todayUTC,
} from "../date";
import { StatusBadge, statusLabel } from "./StatusBadge";
import { CalendarIcon, CheckIcon, EditIcon } from "./icons";
import { VIEW_CONFIG, buildRange, buildSegments } from "../ganttUtils";
import type { TimelineSegment } from "../ganttUtils";

const HEADER_HEIGHT = 62;

type GanttStyle = CSSProperties & {
  "--timeline-w"?: string;
  "--label-w"?: string;
};

interface PositionedSegment {
  segment: TimelineSegment;
  left: number;
  width: number;
}

function positionSegments(
  segments: TimelineSegment[],
  ppd: number,
): PositionedSegment[] {
  return segments.reduce<PositionedSegment[]>((cells, segment) => {
    const previous = cells[cells.length - 1];
    const left = previous ? previous.left + previous.width : 0;
    cells.push({ segment, left, width: segment.days * ppd });
    return cells;
  }, []);
}

interface GanttChartProps {
  activities: Activity[];
  companies: Company[];
  view: ViewMode;
  ganttMode: GanttMode;
  zoom: number;
  loading: boolean;
  onEdit: (activity: Activity) => void;
  onDatesChange: (activity: Activity, start: string, end: string) => void;
}

interface GanttGroup {
  key: string;
  label: string;
  meta: string;
  company: Company;
  activities: Activity[];
  isInactive: boolean;
}

const MODE_CORNER_LABELS: Record<GanttMode, string> = {
  service_company: "Service company",
  clients: "Client / operator",
  rigs: "Drilling rig",
  country: "Country",
};

const MODE_HINTS: Record<GanttMode, string> = {
  service_company: "One bar per company activity · drag or resize to adjust dates",
  clients:
    "Grouped by client / operator · same activity records · drag or resize to adjust dates",
  rigs:
    "Grouped by rig · well is not recorded in the current data model · drag or resize to adjust dates",
  country:
    "Grouped by country · same activity records · drag or resize to adjust dates",
};

function byStartThenTitle(a: Activity, b: Activity): number {
  return (
    a.start_date.localeCompare(b.start_date) ||
    a.title.localeCompare(b.title) ||
    a.id - b.id
  );
}

function rigMeta(activity: Activity): string {
  const rig = activity.rig;
  const details = [
    rig.rig_owner?.name ? `Owner: ${rig.rig_owner.name}` : null,
    rig.contractor ? `Contractor: ${rig.contractor}` : null,
    rig.rig_type ? `Type: ${rig.rig_type}` : null,
    rig.location ? `Location: ${rig.location}` : null,
  ].filter((item): item is string => Boolean(item));
  return `${details.length > 0 ? details.join(" · ") : "Rig metadata not recorded"} · Well: not recorded`;
}

function useLabelWidth(): number {
  const getWidth = () => {
    if (typeof window === "undefined") return 320;
    if (window.matchMedia("(max-width: 720px)").matches) return 218;
    if (window.matchMedia("(max-width: 1120px)").matches) return 268;
    return 320;
  };
  const [width, setWidth] = useState(getWidth);
  useEffect(() => {
    const update = () => setWidth(getWidth());
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);
  return width;
}

function withAlpha(hex: string, alpha: number): string {
  const clean = hex.replace("#", "");
  if (clean.length !== 6) return `rgba(100, 116, 139, ${alpha})`;
  const red = parseInt(clean.slice(0, 2), 16);
  const green = parseInt(clean.slice(2, 4), 16);
  const blue = parseInt(clean.slice(4, 6), 16);
  return `rgba(${red}, ${green}, ${blue}, ${alpha})`;
}

function mixWithWhite(hex: string, amount: number): string {
  const clean = hex.replace("#", "");
  if (clean.length !== 6) return "#f4f6f8";
  const mix = (offset: number) => {
    const channel = parseInt(clean.slice(offset, offset + 2), 16);
    return Math.round(255 * (1 - amount) + channel * amount);
  };
  return `rgb(${mix(0)}, ${mix(2)}, ${mix(4)})`;
}

interface DragState {
  mode: "move" | "start" | "end";
  originX: number;
  initialStart: Date;
  initialEnd: Date;
}

interface GanttRowProps {
  activity: Activity;
  company: Company;
  labelWidth: number;
  timelineWidth: number;
  ppd: number;
  rangeStart: Date;
  onEdit: (activity: Activity) => void;
  onDatesChange: (activity: Activity, start: string, end: string) => void;
}

function GanttRow({
  activity,
  company,
  labelWidth,
  timelineWidth,
  ppd,
  rangeStart,
  onEdit,
  onDatesChange,
}: GanttRowProps) {
  const [drag, setDrag] = useState<DragState | null>(null);
  const [preview, setPreview] = useState<{ start: Date; end: Date } | null>(
    null,
  );
  const previewRef = useRef<{ start: Date; end: Date } | null>(null);
  const movedRef = useRef(false);
  const dragCleanupRef = useRef<(() => void) | null>(null);

  useEffect(
    () => () => {
      dragCleanupRef.current?.();
    },
    [],
  );

  const shownStart = preview?.start ?? parseISODate(activity.start_date);
  const shownEnd = preview?.end ?? parseISODate(activity.end_date);
  const left = diffDays(rangeStart, shownStart) * ppd;
  const barWidth = Math.max((diffDays(shownStart, shownEnd) + 1) * ppd, 9);
  const noteWidth = Math.min(
    Math.max(barWidth, 150),
    Math.max(timelineWidth - left - 6, 60),
  );
  const codes = activity.service_types.map((type) => type.code).join(" · ");
  const sourceLabel =
    activity.source_system.code === "MANUAL"
      ? null
      : activity.source_system.code;
  const tooltip = [
    activity.title,
    codes,
    shortRange(activity.start_date, activity.end_date),
    `Status: ${statusLabel(activity.status)}`,
    `Source: ${activity.source_system.name}`,
    activity.notes ?? "",
  ]
    .filter(Boolean)
    .join("\n");

  const onBarKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onEdit(activity);
    }
  };

  const beginDrag = (
    event: ReactPointerEvent<HTMLElement>,
    mode: DragState["mode"],
  ) => {
    if (event.button !== 0) return;
    event.preventDefault();
    event.stopPropagation();
    dragCleanupRef.current?.();

    const initialStart = parseISODate(activity.start_date);
    const initialEnd = parseISODate(activity.end_date);
    const originX = event.clientX;
    const next = { start: initialStart, end: initialEnd };
    previewRef.current = next;
    movedRef.current = false;
    setPreview(next);
    setDrag({ mode, originX, initialStart, initialEnd });

    // Register drag listeners synchronously in the pointer-down handler so a
    // fast move/up sequence can never land before React attaches an effect.
    const handleMove = (moveEvent: PointerEvent) => {
      const delta = Math.round((moveEvent.clientX - originX) / ppd);
      if (delta !== 0) movedRef.current = true;

      let nextStart = initialStart;
      let nextEnd = initialEnd;
      if (mode === "move") {
        nextStart = addDays(initialStart, delta);
        nextEnd = addDays(initialEnd, delta);
      } else if (mode === "start") {
        nextStart = addDays(initialStart, delta);
        if (nextStart.getTime() > nextEnd.getTime()) nextStart = nextEnd;
      } else {
        nextEnd = addDays(initialEnd, delta);
        if (nextEnd.getTime() < nextStart.getTime()) nextEnd = nextStart;
      }
      const updated = { start: nextStart, end: nextEnd };
      previewRef.current = updated;
      setPreview(updated);
    };

    function cleanup() {
      window.removeEventListener("pointermove", handleMove);
      window.removeEventListener("pointerup", handleUp);
      window.removeEventListener("pointercancel", handleCancel);
      document.body.classList.remove("is-dragging");
      dragCleanupRef.current = null;
    }

    function finish(applyChanges: boolean) {
      cleanup();
      const latest = previewRef.current;
      if (
        applyChanges &&
        latest &&
        movedRef.current &&
        (toISODate(latest.start) !== activity.start_date ||
          toISODate(latest.end) !== activity.end_date)
      ) {
        void onDatesChange(
          activity,
          toISODate(latest.start),
          toISODate(latest.end),
        );
      } else if (applyChanges && !movedRef.current && mode === "move") {
        onEdit(activity);
      }
      setDrag(null);
      setPreview(null);
      previewRef.current = null;
    }

    function handleUp() {
      finish(true);
    }

    function handleCancel() {
      finish(false);
    }

    window.addEventListener("pointermove", handleMove);
    window.addEventListener("pointerup", handleUp);
    window.addEventListener("pointercancel", handleCancel);
    document.body.classList.add("is-dragging");
    dragCleanupRef.current = cleanup;
  };

  return (
    <div
      className="gantt-row"
      data-activity-id={activity.id}
      data-gad-activity-id={activity.gad_activity_id}
    >
      <div
        className="gantt-row-label"
        style={{
          width: labelWidth,
          borderLeftColor: company.color,
        }}
        role="button"
        tabIndex={0}
        onClick={() => onEdit(activity)}
        onKeyDown={onBarKeyDown}
      >
        <div className="row-label-main">
          <span className="row-title" title={activity.title}>
            {activity.title}
          </span>
          <span className="row-edit-hint" aria-hidden="true">
            <EditIcon width={13} height={13} />
          </span>
        </div>
        <span
          className="row-subtitle"
          title={[activity.rig.name, activity.project?.name, activity.customer?.name]
            .filter(Boolean)
            .join(" · ")}
        >
          {activity.rig.name} <span className="row-subtitle-sep">·</span>{" "}
          {activity.project?.name ?? activity.customer?.name ?? "Unassigned project"}
        </span>
        <div className="row-badges">
          <StatusBadge status={activity.status} />
          {sourceLabel && (
            <span
              className={`source-chip ${activity.sync_status === "OVERRIDDEN" ? "overridden" : ""}`}
              title={`${activity.source_system.name}${activity.is_manually_verified ? " · locally verified" : ""}`}
            >
              {activity.is_manually_verified && (
                <CheckIcon width={10} height={10} />
              )}
              {sourceLabel}
            </span>
          )}
        </div>
      </div>

      <div className="gantt-row-track" style={{ width: timelineWidth }}>
        {preview && (
          <div className="gantt-drag-hint" style={{ left, width: barWidth }} />
        )}
        <div
          className={`gantt-bar ${drag ? `dragging drag-${drag.mode}` : ""} ${activity.sync_status === "OVERRIDDEN" ? "is-overridden" : ""}`}
          style={{
            left,
            width: barWidth,
            background: company.color,
            color: company.text_color,
            borderLeftColor: company.accent_color,
          }}
          role="button"
          tabIndex={0}
          aria-label={`${activity.title}, ${formatDate(activity.start_date)} to ${formatDate(activity.end_date)}`}
          title={tooltip}
          onPointerDown={(event) => beginDrag(event, "move")}
          onKeyDown={onBarKeyDown}
        >
          <span className="gantt-bar-handle handle-start" onPointerDown={(event) => beginDrag(event, "start")} />
          <span className="gantt-bar-label">{codes}</span>
          <span className="gantt-bar-handle handle-end" onPointerDown={(event) => beginDrag(event, "end")} />
        </div>
        {activity.notes && (
          <div
            className="gantt-bar-note"
            style={{ left: Math.max(left, 0), width: noteWidth }}
            title={activity.notes}
          >
            {activity.notes}
          </div>
        )}
      </div>
    </div>
  );
}

export function GanttChart({
  activities,
  companies,
  view,
  ganttMode,
  zoom,
  loading,
  onEdit,
  onDatesChange,
}: GanttChartProps) {
  const labelWidth = useLabelWidth();
  const scrollRef = useRef<HTMLDivElement>(null);
  const previousView = useRef<ViewMode | null>(null);
  const previousCount = useRef(0);
  const previousPpd = useRef<number | null>(null);
  const previousSignature = useRef("");
  const activitySignature = activities.map((activity) => activity.id).join(",");

  const config = VIEW_CONFIG[view];
  const ppd = config.basePpd * zoom;
  const { start: rangeStart, end: rangeEnd } = useMemo(
    () => buildRange(activities, view),
    [activities, view],
  );
  const { primary, secondary } = useMemo(
    () => buildSegments({ start: rangeStart, end: rangeEnd }, view),
    [rangeStart, rangeEnd, view],
  );
  const totalDays = diffDays(rangeStart, rangeEnd);
  const timelineWidth = Math.max(totalDays * ppd, 320);

  const groups = useMemo<GanttGroup[]>(() => {
    if (ganttMode === "service_company") {
      const byCompany = new Map<number, Activity[]>();
      const companyById = new Map<number, Company>();
      for (const activity of activities) {
        const linked =
          activity.service_companies && activity.service_companies.length > 0
            ? activity.service_companies
            : [activity.service_company];
        const seen = new Set<number>();
        for (const company of linked) {
          if (!company || seen.has(company.id)) continue;
          seen.add(company.id);
          companyById.set(company.id, company);
          const list = byCompany.get(company.id) ?? [];
          list.push(activity);
          byCompany.set(company.id, list);
        }
      }
      return companies
        .filter((company) => byCompany.has(company.id))
        .map((company) => ({
          key: `company-${company.id}`,
          label: company.name,
          meta: "",
          company,
          activities: [...(byCompany.get(company.id) ?? [])].sort(
            byStartThenTitle,
          ),
          isInactive: !company.is_active,
        }))
        .concat(
          [...byCompany.entries()]
            .filter(
              ([companyId]) =>
                !companies.some((company) => company.id === companyId),
            )
            .map(([companyId, list]) => {
              const company =
                companyById.get(companyId) ?? list[0].service_company;
              return {
                key: `company-${companyId}`,
                label: company.name,
                meta: "",
                company,
                activities: [...list].sort(byStartThenTitle),
                isInactive: !company.is_active,
              };
            }),
        );
    }

    const byKey = new Map<string, GanttGroup>();
    const addToGroup = (
      activity: Activity,
      key: string,
      label: string,
      meta: string,
      isInactive: boolean,
    ) => {
      const existing = byKey.get(key);
      if (existing) {
        existing.activities.push(activity);
        return;
      }
      byKey.set(key, {
        key,
        label,
        meta,
        company: activity.service_company,
        activities: [activity],
        isInactive,
      });
    };

    for (const activity of activities) {
      if (ganttMode === "clients") {
        const customer = activity.customer;
        addToGroup(
          activity,
          customer ? `customer-${customer.id}` : "customer-unassigned",
          customer ? customer.name : "Unassigned customer",
          customer
            ? [customer.code, activity.country.name]
                .filter(Boolean)
                .join(" · ")
            : "No customer recorded on this activity",
          customer ? customer.is_active === false : false,
        );
      } else if (ganttMode === "rigs") {
        addToGroup(
          activity,
          `rig-${activity.rig.id}`,
          activity.rig.name,
          rigMeta(activity),
          activity.rig.is_active === false,
        );
      } else {
        addToGroup(
          activity,
          `country-${activity.country.id}`,
          activity.country.name,
          `Region: ${activity.region.name}`,
          false,
        );
      }
    }

    const list = [...byKey.values()];
    for (const group of list) group.activities.sort(byStartThenTitle);
    return list.sort((a, b) => {
      const aUnassigned = a.key === "customer-unassigned" ? 1 : 0;
      const bUnassigned = b.key === "customer-unassigned" ? 1 : 0;
      return aUnassigned - bUnassigned || a.label.localeCompare(b.label);
    });
  }, [activities, companies, ganttMode]);

  const legendEntries = useMemo(() => {
    if (ganttMode === "service_company") {
      return groups.map((group) => ({
        company: group.company,
        count: group.activities.length,
      }));
    }
    const companyById = new Map<number, Company>();
    const activityIdsByCompany = new Map<number, Set<number>>();
    for (const activity of activities) {
      const linked =
        activity.service_companies && activity.service_companies.length > 0
          ? activity.service_companies
          : [activity.service_company];
      for (const company of linked) {
        if (!company) continue;
        companyById.set(company.id, company);
        const ids = activityIdsByCompany.get(company.id) ?? new Set<number>();
        ids.add(activity.id);
        activityIdsByCompany.set(company.id, ids);
      }
    }
    return companies
      .filter((company) => activityIdsByCompany.has(company.id))
      .map((company) => ({
        company,
        count: activityIdsByCompany.get(company.id)?.size ?? 0,
      }));
  }, [activities, companies, ganttMode, groups]);

  const today = todayUTC();
  const todayOffset = diffDays(rangeStart, today);
  const showToday = todayOffset >= 0 && todayOffset <= totalDays;

  useEffect(() => {
    const element = scrollRef.current;
    if (!element) return;
    const hasData = activities.length > 0;
    const previous = previousSignature.current;
    const idsChanged = previous !== activitySignature;
    previousSignature.current = activitySignature;
    const shouldScroll =
      previousView.current !== view ||
      (previousCount.current === 0 && hasData);
    previousView.current = view;
    previousCount.current = activities.length;
    if (shouldScroll) {
      if (!hasData) {
        element.scrollLeft = 0;
        return;
      }
      const anchor =
        today.getTime() >= rangeStart.getTime() &&
        today.getTime() <= rangeEnd.getTime()
          ? today
          : parseISODate(activities[0].start_date);
      const target = Math.max(
        0,
        diffDays(rangeStart, addDays(anchor, -5)) * ppd - 8,
      );
      element.scrollLeft = target;
      return;
    }
    // A filter or search change should never leave the visible bars hidden
    // underneath the sticky row-label column.
    if (previous !== "" && idsChanged && hasData) {
      const earliest = activities.reduce((current, activity) =>
        activity.start_date < current.start_date ? activity : current,
      );
      const left = diffDays(rangeStart, parseISODate(earliest.start_date)) * ppd;
      const stickyRight = element.scrollLeft + labelWidth;
      const viewRight = element.scrollLeft + element.clientWidth;
      if (left < stickyRight + 8 || left > viewRight - 80) {
        element.scrollLeft = Math.max(0, left - labelWidth - 24);
      }
    }
  }, [
    activities,
    activitySignature,
    view,
    ganttMode,
    rangeStart,
    rangeEnd,
    ppd,
    today,
    labelWidth,
  ]);

  useLayoutEffect(() => {
    const element = scrollRef.current;
    if (!element) return;
    if (previousPpd.current != null && previousPpd.current !== ppd) {
      const centre = element.scrollLeft + element.clientWidth / 2;
      const next = centre * (ppd / previousPpd.current) - element.clientWidth / 2;
      element.scrollLeft = Math.max(0, next);
    }
    previousPpd.current = ppd;
  }, [ppd]);

  const innerStyle: GanttStyle = {
    "--timeline-w": `${timelineWidth}px`,
    "--label-w": `${labelWidth}px`,
  };

  const secondaryCells = positionSegments(secondary, ppd);
  const primaryCells = positionSegments(primary, ppd);

  return (
    <section
      className="gantt-card"
      aria-label="Activity timeline"
      data-gantt-mode={ganttMode}
      data-activity-count={activities.length}
    >
      <div className="gantt-card-head">
        <div className="gantt-card-title">
          <span className="eyebrow">Operational timeline</span>
          <strong>
            {activities.length} activity window{activities.length === 1 ? "" : "s"}
          </strong>
          <span className="gantt-card-hint">{MODE_HINTS[ganttMode]}</span>
        </div>
        <div className="gantt-legend" aria-label="Company legend">
          {legendEntries.map((entry) => (
            <span className="legend-item" key={entry.company.id}>
              <span
                className="legend-swatch"
                style={{
                  background: entry.company.color,
                  boxShadow: `inset 0 0 0 2px ${entry.company.accent_color}`,
                }}
              />
              <span>{entry.company.name}</span>
              <b>{entry.count}</b>
            </span>
          ))}
          {legendEntries.length === 0 && (
            <span className="legend-empty">No companies in this view</span>
          )}
        </div>
      </div>

      <div className="gantt-scroll" ref={scrollRef}>
        <div className="gantt-inner" style={innerStyle}>
          <div className="gantt-head" style={{ height: HEADER_HEIGHT }}>
            <div className="gantt-corner" style={{ width: labelWidth }}>
              <span className="gantt-corner-eyebrow">
                {MODE_CORNER_LABELS[ganttMode]}
              </span>
              <span className="gantt-corner-title">Activity window</span>
            </div>
            <div
              className="gantt-header-timeline"
              style={{ width: timelineWidth }}
            >
              <div className="gantt-scale gantt-scale-primary">
                {primaryCells.map((cell) => (
                  <div
                    className="gantt-scale-cell primary-cell"
                    key={`p-${cell.segment.start.toISOString()}`}
                    style={{ width: cell.width }}
                    title={cell.segment.label}
                  >
                    {cell.segment.label}
                  </div>
                ))}
              </div>
              <div className="gantt-scale gantt-scale-secondary">
                {secondaryCells.map((cell) => (
                  <div
                    className={`gantt-scale-cell secondary-cell ${cell.segment.isWeekend ? "weekend" : ""}`}
                    key={`s-${cell.segment.start.toISOString()}`}
                    style={{ width: cell.width }}
                    title={formatDateWithWeekday(cell.segment.start)}
                  >
                    {cell.segment.label}
                  </div>
                ))}
              </div>
              {showToday && (
                <div
                  className="today-head-flag"
                  style={{ left: todayOffset * ppd }}
                >
                  Today
                </div>
              )}
            </div>
          </div>

          <div className="gantt-body">
            <div
              className="gantt-background"
              style={{
                left: labelWidth,
                width: timelineWidth,
                top: HEADER_HEIGHT,
              }}
              aria-hidden="true"
            >
              {secondaryCells.map((cell) => (
                <div
                  key={`bg-${cell.segment.start.toISOString()}`}
                  className={`gantt-bg-cell ${cell.segment.isWeekend ? "weekend" : ""}`}
                  style={{ left: cell.left, width: cell.width }}
                />
              ))}
              {primaryCells.map((cell) => (
                <div
                  key={`bg-p-${cell.segment.start.toISOString()}`}
                  className="gantt-bg-primary"
                  style={{ left: cell.left }}
                />
              ))}
              {showToday && (
                <div
                  className="gantt-today-line"
                  style={{ left: todayOffset * ppd }}
                />
              )}
            </div>

            {groups.length === 0 ? (
              <div className="gantt-empty">
                <div className="gantt-empty-icon">
                  <CalendarIcon width={28} height={28} />
                </div>
                <strong>
                  {loading ? "Loading activity windows…" : "No activity windows match this view"}
                </strong>
                <span>
                  {loading
                    ? "Fetching the shared operational plan."
                    : "Adjust filters, choose another hierarchy node, or create a new activity window."}
                </span>
              </div>
            ) : (
              groups.map((group) => (
                <Fragment key={group.key}>
                  <div className="gantt-group-row">
                    <div
                      className="gantt-group-label"
                      style={{
                        width: labelWidth,
                        background: mixWithWhite(group.company.color, 0.14),
                      }}
                    >
                      <span
                        className="company-dot"
                        style={{
                          background: group.company.color,
                          boxShadow: `0 0 0 3px ${withAlpha(group.company.accent_color, 0.4)}`,
                        }}
                      />
                      <div className="group-copy">
                        <strong title={group.label}>{group.label}</strong>
                        {group.meta && (
                          <span className="group-meta" title={group.meta}>
                            {group.meta}
                          </span>
                        )}
                      </div>
                      <span className="group-count">
                        {group.activities.length} bar
                        {group.activities.length === 1 ? "" : "s"}
                      </span>
                      {group.isInactive && (
                        <span className="inactive-chip">inactive</span>
                      )}
                    </div>
                    <div
                      className="gantt-group-band"
                      style={{
                        width: timelineWidth,
                        background: withAlpha(group.company.color, 0.06),
                      }}
                    />
                  </div>
                  {group.activities.map((activity) => (
                    <GanttRow
                      key={`${group.key}-${activity.id}`}
                      activity={activity}
                      company={
                        ganttMode === "service_company"
                          ? group.company
                          : activity.service_company
                      }
                      labelWidth={labelWidth}
                      timelineWidth={timelineWidth}
                      ppd={ppd}
                      rangeStart={rangeStart}
                      onEdit={onEdit}
                      onDatesChange={onDatesChange}
                    />
                  ))}
                </Fragment>
              ))
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
