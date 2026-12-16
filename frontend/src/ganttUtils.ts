import type { Activity, ViewMode } from "./types";
import {
  addDays,
  addMonths,
  addQuarters,
  dayShort,
  diffDays,
  maxDate,
  minDate,
  monthLong,
  monthShort,
  parseISODate,
  quarterLabel,
  quarterShort,
  startOfMonth,
  startOfQuarter,
  startOfWeek,
  startOfYear,
  todayUTC,
} from "./date";

export interface ViewConfig {
  basePpd: number;
  zoomMin: number;
  zoomMax: number;
  minDays: number;
}

export const VIEW_CONFIG: Record<ViewMode, ViewConfig> = {
  week: { basePpd: 28, zoomMin: 0.45, zoomMax: 2.6, minDays: 56 },
  month: { basePpd: 10, zoomMin: 0.5, zoomMax: 2.8, minDays: 150 },
  quarter: { basePpd: 4.5, zoomMin: 0.6, zoomMax: 3, minDays: 300 },
  year: { basePpd: 3, zoomMin: 0.6, zoomMax: 3.2, minDays: 550 },
};

export interface TimelineSegment {
  start: Date;
  end: Date;
  days: number;
  label: string;
  isWeekend: boolean;
}

export interface TimelineRange {
  start: Date;
  end: Date;
}

function nextMonthStart(value: Date): Date {
  return addMonths(startOfMonth(value), 1);
}

function nextQuarterStart(value: Date): Date {
  return addQuarters(startOfQuarter(value), 1);
}

function nextYearStart(value: Date): Date {
  return new Date(Date.UTC(value.getUTCFullYear() + 1, 0, 1));
}

function nextWeekStart(value: Date): Date {
  return addDays(startOfWeek(value), 7);
}

export function buildRange(
  activities: Activity[],
  view: ViewMode,
): TimelineRange {
  const config = VIEW_CONFIG[view];
  const today = todayUTC();

  let minStart = today;
  let maxEnd = today;
  if (activities.length > 0) {
    minStart = parseISODate(activities[0].start_date);
    maxEnd = parseISODate(activities[0].end_date);
    for (const activity of activities) {
      minStart = minDate(minStart, parseISODate(activity.start_date));
      maxEnd = maxDate(maxEnd, parseISODate(activity.end_date));
    }
  }

  let start: Date;
  let end: Date;
  switch (view) {
    case "week":
      start = startOfWeek(addDays(minStart, -10));
      end = addDays(startOfWeek(addDays(maxEnd, 16)), 7);
      break;
    case "month":
      start = startOfMonth(addDays(minStart, -18));
      end = addMonths(startOfMonth(addDays(maxEnd, 24)), 1);
      break;
    case "quarter":
      start = startOfQuarter(addDays(minStart, -30));
      end = addQuarters(startOfQuarter(addDays(maxEnd, 45)), 1);
      break;
    case "year":
      start = startOfYear(addDays(minStart, -45));
      end = nextYearStart(startOfYear(addDays(maxEnd, 60)));
      break;
  }

  if (activities.length === 0) {
    start =
      view === "week"
        ? startOfWeek(addDays(today, -14))
        : view === "month"
          ? startOfMonth(addDays(today, -21))
          : view === "quarter"
            ? startOfQuarter(addDays(today, -30))
            : startOfYear(today);
    end = addDays(start, config.minDays);
  } else if (diffDays(start, end) < config.minDays) {
    end = addDays(start, config.minDays);
  }

  return { start, end };
}

function makeSegments(
  range: TimelineRange,
  nextStart: (cursor: Date) => Date,
  label: (start: Date, end: Date) => string,
  weekend: (start: Date) => boolean = () => false,
): TimelineSegment[] {
  const segments: TimelineSegment[] = [];
  let cursor = range.start;
  let guard = 0;
  while (cursor.getTime() < range.end.getTime() && guard < 2000) {
    guard += 1;
    const candidate = nextStart(cursor);
    const segmentEnd = minDate(candidate, range.end);
    const days = diffDays(cursor, segmentEnd);
    if (days <= 0) break;
    segments.push({
      start: cursor,
      end: segmentEnd,
      days,
      label: label(cursor, segmentEnd),
      isWeekend: weekend(cursor),
    });
    cursor = segmentEnd;
  }
  return segments;
}

export function buildSegments(
  range: TimelineRange,
  view: ViewMode,
): { primary: TimelineSegment[]; secondary: TimelineSegment[] } {
  switch (view) {
    case "week":
      return {
        primary: makeSegments(range, nextMonthStart, (start) =>
          monthLong(start),
        ),
        secondary: makeSegments(
          range,
          (cursor) => addDays(cursor, 1),
          (start) => String(start.getUTCDate()),
          (start) => start.getUTCDay() === 0 || start.getUTCDay() === 6,
        ),
      };
    case "month":
      return {
        primary: makeSegments(range, nextMonthStart, (start) =>
          monthLong(start),
        ),
        secondary: makeSegments(range, nextWeekStart, (start) =>
          dayShort(start),
        ),
      };
    case "quarter":
      return {
        primary: makeSegments(range, nextQuarterStart, (start) =>
          quarterLabel(start),
        ),
        secondary: makeSegments(range, nextMonthStart, (start) =>
          monthShort(start),
        ),
      };
    case "year":
      return {
        primary: makeSegments(range, nextYearStart, (start) =>
          String(start.getUTCFullYear()),
        ),
        secondary: makeSegments(range, nextQuarterStart, (start) =>
          quarterShort(start),
        ),
      };
  }
}

export const WEEKDAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
