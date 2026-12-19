import type { TaskItem } from "../types";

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
