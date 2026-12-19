import type { FreeSlot, TaskItem } from "../types";

const pad = (n: number) => String(n).padStart(2, "0");

/** "2026-12-21" + "10:00" in the person's own zone as an ISO time with that zone's offset. null if it is not a real time. */
export function offsetIso(date: string, time: string): string | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !/^\d{2}:\d{2}$/.test(time)) return null;
  const moment = new Date(`${date}T${time}:00`);
  if (Number.isNaN(moment.getTime())) return null;
  const offset = -moment.getTimezoneOffset();
  const sign = offset < 0 ? "-" : "+";
  const abs = Math.abs(offset);
  return `${date}T${time}:00${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`;
}

/** The date and time boxes' values for a saved ISO time, in the person's own zone. */
export function inputsFromIso(iso: string | null | undefined): { date: string; time: string } | null {
  if (!iso) return null;
  const moment = new Date(iso);
  if (Number.isNaN(moment.getTime())) return null;
  return {
    date: `${moment.getFullYear()}-${pad(moment.getMonth() + 1)}-${pad(moment.getDate())}`,
    time: `${pad(moment.getHours())}:${pad(moment.getMinutes())}`,
  };
}

/** What is wrong with a time block, or null when it can be saved. */
export function scheduleProblem(date: string, start: string, end: string): string | null {
  const from = offsetIso(date, start), to = offsetIso(date, end);
  if (!date || !start || !end || !from || !to) return "Pick a date and both times.";
  const minutes = (new Date(to).getTime() - new Date(from).getTime()) / 60000;
  if (minutes <= 0) return "The end must be after the start.";
  if (minutes < 5) return "A block is at least 5 minutes.";
  if (minutes > 12 * 60) return "A block is at most 12 hours.";
  return null;
}

/** An hour at the start of a free gap, or the whole gap when it is shorter. */
export function blockFromSlot(slot: Pick<FreeSlot, "start_iso" | "end_iso">, minutes = 60): { date: string; start: string; end: string } | null {
  const from = inputsFromIso(slot.start_iso);
  const begins = new Date(slot.start_iso), ends = new Date(slot.end_iso);
  if (!from || Number.isNaN(ends.getTime())) return null;
  const last = new Date(Math.min(ends.getTime(), begins.getTime() + minutes * 60000));
  const to = inputsFromIso(last.toISOString());
  return to && to.date === from.date ? { date: from.date, start: from.time, end: to.time } : null;
}

/** "Mon 21 Dec, 10:00–11:00". The day is left out when it is today. */
export function blockLabel(start: string, end: string, today: Date = new Date()): string {
  const from = new Date(start), to = new Date(end);
  if (Number.isNaN(from.getTime()) || Number.isNaN(to.getTime())) return "";
  const clock = (d: Date) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  const sameDay = from.toDateString() === today.toDateString();
  const day = sameDay ? "Today" : from.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
  return `${day}, ${clock(from)}–${clock(to)}`;
}

export function isScheduled(task: Pick<TaskItem, "scheduled_start" | "scheduled_end">): boolean {
  return !!task.scheduled_start && !!task.scheduled_end;
}
