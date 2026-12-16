const MS_PER_DAY = 86_400_000;

export function parseISODate(value: string): Date {
  const [year, month, day] = value.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day));
}

export function toISODate(value: Date): string {
  return value.toISOString().slice(0, 10);
}

export function todayUTC(): Date {
  const now = new Date();
  return new Date(
    Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()),
  );
}

export function addDays(value: Date, amount: number): Date {
  return new Date(value.getTime() + amount * MS_PER_DAY);
}

export function diffDays(start: Date, end: Date): number {
  return Math.round((end.getTime() - start.getTime()) / MS_PER_DAY);
}

export function minDate(a: Date, b: Date): Date {
  return a.getTime() <= b.getTime() ? a : b;
}

export function maxDate(a: Date, b: Date): Date {
  return a.getTime() >= b.getTime() ? a : b;
}

export function clampDate(value: Date, min: Date, max: Date): Date {
  if (value.getTime() < min.getTime()) return min;
  if (value.getTime() > max.getTime()) return max;
  return value;
}

export function startOfWeek(value: Date): Date {
  const day = value.getUTCDay();
  const offset = day === 0 ? -6 : 1 - day;
  return addDays(value, offset);
}

export function startOfMonth(value: Date): Date {
  return new Date(Date.UTC(value.getUTCFullYear(), value.getUTCMonth(), 1));
}

export function startOfQuarter(value: Date): Date {
  const quarterMonth = Math.floor(value.getUTCMonth() / 3) * 3;
  return new Date(Date.UTC(value.getUTCFullYear(), quarterMonth, 1));
}

export function startOfYear(value: Date): Date {
  return new Date(Date.UTC(value.getUTCFullYear(), 0, 1));
}

export function addMonths(value: Date, amount: number): Date {
  return new Date(
    Date.UTC(value.getUTCFullYear(), value.getUTCMonth() + amount, 1),
  );
}

export function addQuarters(value: Date, amount: number): Date {
  return addMonths(value, amount * 3);
}

export function endOfMonth(value: Date): Date {
  return addDays(addMonths(startOfMonth(value), 1), -1);
}

export function isWeekend(value: Date): boolean {
  const day = value.getUTCDay();
  return day === 0 || day === 6;
}

const shortMonthFormatter = new Intl.DateTimeFormat("en-AU", {
  month: "short",
  timeZone: "UTC",
});
const longMonthFormatter = new Intl.DateTimeFormat("en-AU", {
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});
const dayFormatter = new Intl.DateTimeFormat("en-AU", {
  day: "numeric",
  month: "short",
  timeZone: "UTC",
});
const fullFormatter = new Intl.DateTimeFormat("en-AU", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const weekdayFormatter = new Intl.DateTimeFormat("en-AU", {
  weekday: "short",
  day: "numeric",
  month: "short",
  timeZone: "UTC",
});

export function monthShort(value: Date): string {
  return shortMonthFormatter.format(value);
}

export function monthLong(value: Date): string {
  return longMonthFormatter.format(value);
}

export function dayShort(value: Date): string {
  return dayFormatter.format(value);
}

export function formatDate(value: string | Date): string {
  return fullFormatter.format(
    typeof value === "string" ? parseISODate(value) : value,
  );
}

export function formatDateWithWeekday(value: Date): string {
  return weekdayFormatter.format(value);
}

export function quarterLabel(value: Date): string {
  return `Q${Math.floor(value.getUTCMonth() / 3) + 1} ${value.getUTCFullYear()}`;
}

export function quarterShort(value: Date): string {
  return `Q${Math.floor(value.getUTCMonth() / 3) + 1}`;
}

export function daysBetweenInclusive(start: string, end: string): number {
  return diffDays(parseISODate(start), parseISODate(end)) + 1;
}

export function shortRange(start: string, end: string): string {
  return `${formatDate(start)} – ${formatDate(end)}`;
}
