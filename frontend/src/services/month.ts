import type { CalendarEventSummary, TaskItem } from "../types";

const pad = (n: number) => String(n).padStart(2, "0");
export const dayKey = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** The day a task sits on in the month view: its planned time if it has one, otherwise its due date. */
export function taskDay(task: Pick<TaskItem, "scheduled_start" | "due_date">): string | null {
  if (task.scheduled_start) {
    const start = new Date(task.scheduled_start);
    if (!Number.isNaN(start.getTime())) return dayKey(start);
  }
  return task.due_date && /^\d{4}-\d{2}-\d{2}$/.test(task.due_date) ? task.due_date : null;
}

export interface Cell { date: string; day: number; inMonth: boolean }

/** Whole weeks, Monday first, that cover the month. `month` is 0 to 11. */
export function monthGrid(year: number, month: number): Cell[] {
  const first = new Date(year, month, 1);
  const lead = (first.getDay() + 6) % 7;
  const total = Math.ceil((lead + new Date(year, month + 1, 0).getDate()) / 7) * 7;
  return Array.from({ length: total }, (_, index) => {
    const d = new Date(year, month, 1 - lead + index);
    return { date: dayKey(d), day: d.getDate(), inMonth: d.getMonth() === month };
  });
}

/** Tasks grouped by day. Planned ones come first in time order, then the rest in the order given. */
export function tasksByDay(tasks: TaskItem[]): Map<string, TaskItem[]> {
  const byDay = new Map<string, TaskItem[]>();
  for (const task of tasks) {
    const day = taskDay(task);
    if (day) byDay.set(day, [...(byDay.get(day) ?? []), task]);
  }
  for (const [day, list] of byDay) {
    byDay.set(day, [...list].sort((a, b) =>
      (a.scheduled_start ? 0 : 1) - (b.scheduled_start ? 0 : 1) ||
      (a.scheduled_start ?? "").localeCompare(b.scheduled_start ?? "")));
  }
  return byDay;
}

/** Open tasks with no day at all. */
export const undated = (tasks: TaskItem[]) => tasks.filter(t => !t.completed && !taskDay(t));

export function shiftMonth(year: number, month: number, by: number): { year: number; month: number } {
  const d = new Date(year, month + by, 1);
  return { year: d.getFullYear(), month: d.getMonth() };
}

export const monthTitle = (year: number, month: number) =>
  new Date(year, month, 1).toLocaleDateString("en-GB", { month: "long", year: "numeric" });

/** Calendar events grouped by day, in time order with all-day events first. A multi-day all-day event appears on each of its days. */
export function eventsByDay(events: CalendarEventSummary[]): Map<string, CalendarEventSummary[]> {
  const byDay = new Map<string, CalendarEventSummary[]>();
  const add = (day: string, event: CalendarEventSummary) => byDay.set(day, [...(byDay.get(day) ?? []), event]);
  for (const event of events) {
    if (event.is_all_day) {
      const first = new Date(event.start_iso + "T00:00:00"), end = new Date(event.end_iso + "T00:00:00");
      if (Number.isNaN(first.getTime()) || Number.isNaN(end.getTime())) continue;
      // The end date is exclusive. The cap keeps a malformed event from filling the calendar.
      for (let d = new Date(first), n = 0; d < end && n < 42; d.setDate(d.getDate() + 1), n++) add(dayKey(d), event);
      if (end <= first) add(dayKey(first), event);
    } else {
      const start = new Date(event.start_iso);
      if (!Number.isNaN(start.getTime())) add(dayKey(start), event);
    }
  }
  for (const [day, list] of byDay) {
    byDay.set(day, [...list].sort((a, b) =>
      Number(b.is_all_day) - Number(a.is_all_day) || a.start_iso.localeCompare(b.start_iso)));
  }
  return byDay;
}

/** First and last day shown by a month grid. */
export function gridRange(cells: Array<{ date: string }>): { first: string; last: string } {
  return { first: cells[0].date, last: cells[cells.length - 1].date };
}

/** How many tasks, and how many distinct Google events, fall inside the month the grid shows.
 *  Events are counted only when they are visible, so switching them off leaves just the Nexora tasks. */
export function monthCounts(
  cells: Cell[], tasks: Map<string, TaskItem[]>, events: Map<string, CalendarEventSummary[]>, showEvents: boolean,
): { tasks: number; events: number; total: number } {
  const days = cells.filter(c => c.inMonth).map(c => c.date);
  const taskCount = days.reduce((sum, day) => sum + (tasks.get(day)?.length ?? 0), 0);
  const seen = new Set<string>();
  if (showEvents) for (const day of days) for (const event of events.get(day) ?? []) seen.add(event.id);
  return { tasks: taskCount, events: seen.size, total: taskCount + seen.size };
}
