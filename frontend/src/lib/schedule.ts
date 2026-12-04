/**
 * 32 slice D: the calendar's browser-free helpers.
 *
 * A day bucket is decided in the tenant's timezone, not the browser's, so a
 * booking at 09:00 in Sydney stays on Monday for an owner travelling overseas.
 * Everything here is pure; the page only renders what these return.
 */

import { labelFor } from "./selling-modes";

export interface ScheduleOrder {
  id: string;
  ref_code: string;
  status: string;
  state: string;
  fulfillment_mode: string | null;
  time_mode: string | null;
  starts_at: string | null;
  ends_at: string | null;
  promise_at: string | null;
  total_cents: number | null;
  timezone: string | null;
}

export interface ScheduleDay {
  /** YYYY-MM-DD in the tenant timezone, the stable React key. */
  key: string;
  /** "Today", "Tomorrow", or "Monday 7 December". */
  label: string;
  orders: ScheduleOrder[];
}

/** An order's calendar moment: a booked start wins over an asap promise. */
export function scheduleMoment(
  order: Pick<ScheduleOrder, "starts_at" | "promise_at">,
): string | null {
  return order.starts_at ?? order.promise_at;
}

function validDate(iso: string | null): Date | null {
  if (!iso) return null;
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? null : date;
}

function zoneOrUtc(timeZone: string): string {
  try {
    new Intl.DateTimeFormat("en-CA", { timeZone });
    return timeZone;
  } catch {
    return "UTC";
  }
}

function dayParts(date: Date, timeZone: string): { year: string; month: string; day: string } {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(date);
  const values: Record<string, string> = {};
  for (const part of parts) {
    if (part.type !== "literal") values[part.type] = part.value;
  }
  return { year: values.year ?? "", month: values.month ?? "", day: values.day ?? "" };
}

export function dayKey(iso: string, timeZone: string): string | null {
  const date = validDate(iso);
  if (!date) return null;
  const { year, month, day } = dayParts(date, zoneOrUtc(timeZone));
  return `${year}-${month}-${day}`;
}

/** The next calendar day for a YYYY-MM-DD key, independent of any timezone. */
function nextDayKey(key: string): string {
  const [year, month, day] = key.split("-").map(Number);
  return new Date(Date.UTC(year ?? 0, (month ?? 1) - 1, (day ?? 1) + 1))
    .toISOString()
    .slice(0, 10);
}

export function dayLabel(iso: string, timeZone: string, now: Date = new Date()): string {
  const zone = zoneOrUtc(timeZone);
  const key = dayKey(iso, zone);
  if (!key) return "";
  const today = dayKey(now.toISOString(), zone);
  if (key === today) return "Today";
  // Add a calendar day in the tenant zone, not 24 hours: a DST day is 23 or 25
  // hours long, so the arithmetic day and the wall-clock day can disagree.
  if (today && key === nextDayKey(today)) return "Tomorrow";
  const date = validDate(iso);
  if (!date) return "";
  return new Intl.DateTimeFormat("en-AU", {
    timeZone: zone,
    weekday: "long",
    day: "numeric",
    month: "long",
  })
    .format(date)
    .replace(",", "");
}

export function formatTime(iso: string, timeZone: string): string {
  const date = validDate(iso);
  if (!date) return "";
  return new Intl.DateTimeFormat("en-AU", {
    timeZone: zoneOrUtc(timeZone),
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

/** An order's calendar time: a range for a window, a single moment otherwise. */
export function formatMoment(order: ScheduleOrder, timeZone: string): string {
  const moment = scheduleMoment(order);
  if (!moment) return "";
  if (order.time_mode === "window" && order.ends_at) {
    return `${formatTime(moment, timeZone)} - ${formatTime(order.ends_at, timeZone)}`;
  }
  return formatTime(moment, timeZone);
}

/** Group an already-sorted schedule response into tenant-timezone day buckets. */
export function groupByDay(
  orders: ScheduleOrder[],
  timeZone: string,
  now: Date = new Date(),
): ScheduleDay[] {
  const zone = zoneOrUtc(timeZone);
  const sorted = orders
    .map((order) => ({ order, moment: scheduleMoment(order) }))
    .filter((entry): entry is { order: ScheduleOrder; moment: string } => Boolean(entry.moment))
    .sort((a, b) => Date.parse(a.moment) - Date.parse(b.moment));

  const days = new Map<string, ScheduleDay>();
  for (const { order, moment } of sorted) {
    const key = dayKey(moment, zone);
    if (!key) continue;
    const day = days.get(key) ?? { key, label: dayLabel(moment, zone, now), orders: [] };
    day.orders.push(order);
    days.set(key, day);
  }
  return [...days.values()];
}

/** The Work destination's name, with the neutral "Work" fallback. */
export function workLabel(
  ordering?: { labels?: Partial<Record<string, string>> } | null,
): string {
  return labelFor(ordering?.labels, "work");
}

const FULFILLMENT_LABELS: Record<string, string> = {
  in_house: "Eat in",
  pickup: "Pickup",
  delivery: "Delivery",
  onsite: "On site",
  remote: "Remote",
  digital: "Digital",
  shipping: "Shipping",
};

export function fulfillmentLabel(mode: string | null): string {
  if (!mode) return "";
  return FULFILLMENT_LABELS[mode] ?? mode.replace(/_/g, " ");
}
