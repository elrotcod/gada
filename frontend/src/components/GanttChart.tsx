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
import type { Activity, Company, ViewMode } from "../types";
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
  zoom: number;
  loading: boolean;
  onEdit: (activity: Activity) => void;
  onDatesChange: (activity: Activity, start: string, end: string) => void;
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

  useEffect(() => {
    if (!drag) return;

    const handleMove = (event: PointerEvent) => {
      const delta = Math.round((event.clientX - drag.originX) / ppd);
      if (delta !== 0) movedRef.current = true;

      let nextStart = drag.initialStart;
      let nextEnd = drag.initialEnd;
      if (drag.mode === "move") {
        nextStart = addDays(drag.initialStart, delta);
        nextEnd = addDays(drag.initialEnd, delta);
      } else if (drag.mode === "start") {
        nextStart = addDays(drag.initialStart, delta);
        if (nextStart.getTime() > nextEnd.getTime()) nextStart = nextEnd;
      } else {
        nextEnd = addDays(drag.initialEnd, delta);
        if (nextEnd.getTime() < nextStart.getTime()) nextEnd = nextStart;
      }
      const next = { start: nextStart, end: nextEnd };
      previewRef.current = next;
      setPreview(next);
    };

    const handleUp = () => {
      const next = previewRef.current;
      if (next && movedRef.current) {
        const start = toISODate(next.start);
        const end = toISODate(next.end);
        if (start !== activity.start_date || end !== activity.end_date) {
          void onDatesChange(activity, start, end);
        }
      } else if (!movedRef.current && drag.mode === "move") {
        onEdit(activity);
      }
      setDrag(null);
      setPreview(null);
      previewRef.current = null;
    };

    window.addEventListener("pointermove", handleMove);
    window.addEventListener("pointerup", handleUp);
    document.body.classList.add("is-dragging");
    return () => {
      window.removeEventListener("pointermove", handleMove);
      window.removeEventListener("pointerup", handleUp);
      document.body.classList.remove("is-dragging");
    };
  }, [drag, ppd, activity, onEdit, onDatesChange]);

  const beginDrag = (
    event: ReactPointerEvent<HTMLElement>,
    mode: DragState["mode"],
  ) => {
    if (event.button !== 0) return;
    event.preventDefault();
    event.stopPropagation();
    const initialStart = parseISODate(activity.start_date);
    const initialEnd = parseISODate(activity.end_date);
    const next = { start: initialStart, end: initialEnd };
    previewRef.current = next;
    movedRef.current = false;
    setPreview(next);
    setDrag({ mode, originX: event.clientX, initialStart, initialEnd });
  };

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

  return (
    <div className="gantt-row">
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

  const groups = useMemo(() => {
    const byCompany = new Map<number, Activity[]>();
    const companyById = new Map<number, Company>();
    for (const activity of activities) {
      const linked =
        activity.service_companies && activity.service_companies.length > 0
          ? activity.service_companies
          : [activity.service_company];
      for (const company of linked) {
        if (!company) continue;
        companyById.set(company.id, company);
        const list = byCompany.get(company.id) ?? [];
        list.push(activity);
        byCompany.set(company.id, list);
      }
    }
    return companies
      .filter((company) => byCompany.has(company.id))
      .map((company) => ({
        company,
        activities: [...(byCompany.get(company.id) ?? [])].sort(
          (a, b) =>
            a.start_date.localeCompare(b.start_date) ||
            a.title.localeCompare(b.title),
        ),
      }))
      .concat(
        [...byCompany.entries()]
          .filter(
            ([companyId]) =>
              !companies.some((company) => company.id === companyId),
          )
          .map(([companyId, list]) => ({
            company: companyById.get(companyId) ?? list[0].service_company,
            activities: [...list].sort(
              (a, b) =>
                a.start_date.localeCompare(b.start_date) ||
                a.title.localeCompare(b.title),
            ),
          })),
      );
  }, [activities, companies]);

  const today = todayUTC();
  const todayOffset = diffDays(rangeStart, today);
  const showToday = todayOffset >= 0 && todayOffset <= totalDays;

  useEffect(() => {
    const element = scrollRef.current;
    if (!element) return;
    const hasData = activities.length > 0;
    const shouldScroll =
      previousView.current !== view ||
      (previousCount.current === 0 && hasData);
    previousView.current = view;
    previousCount.current = activities.length;
    if (!shouldScroll) return;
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
  }, [activities, view, rangeStart, rangeEnd, ppd, today]);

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
    <section className="gantt-card" aria-label="Activity timeline">
      <div className="gantt-card-head">
        <div className="gantt-card-title">
          <span className="eyebrow">Operational timeline</span>
          <strong>
            {activities.length} activity window{activities.length === 1 ? "" : "s"}
          </strong>
          <span className="gantt-card-hint">
            One bar per company activity · drag or resize to adjust dates
          </span>
        </div>
        <div className="gantt-legend" aria-label="Company legend">
          {groups.map((group) => (
            <span className="legend-item" key={group.company.id}>
              <span
                className="legend-swatch"
                style={{
                  background: group.company.color,
                  boxShadow: `inset 0 0 0 2px ${group.company.accent_color}`,
                }}
              />
              <span>{group.company.name}</span>
              <b>{group.activities.length}</b>
            </span>
          ))}
          {groups.length === 0 && (
            <span className="legend-empty">No companies in this view</span>
          )}
        </div>
      </div>

      <div className="gantt-scroll" ref={scrollRef}>
        <div className="gantt-inner" style={innerStyle}>
          <div className="gantt-head" style={{ height: HEADER_HEIGHT }}>
            <div className="gantt-corner" style={{ width: labelWidth }}>
              <span className="gantt-corner-eyebrow">Service company</span>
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
                <Fragment key={group.company.id}>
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
                      <strong>{group.company.name}</strong>
                      <span className="group-count">
                        {group.activities.length} bar
                        {group.activities.length === 1 ? "" : "s"}
                      </span>
                      {!group.company.is_active && (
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
                      key={activity.id}
                      activity={activity}
                      company={group.company}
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
