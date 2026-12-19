import type { TaskItem } from "../types";

const dayOf = (task: Pick<TaskItem, "due_date">) => task.due_date ?? "";

/** Open tasks first, soonest due date first, tasks without a date after those, done tasks last.
 *  Ties keep the order they were added. Returns a new list. */
export function sortTasks<T extends Pick<TaskItem, "completed" | "due_date" | "created_at">>(tasks: T[]): T[] {
  return [...tasks].sort((a, b) =>
    Number(a.completed) - Number(b.completed) ||
    Number(!dayOf(a)) - Number(!dayOf(b)) ||
    dayOf(a).localeCompare(dayOf(b)) ||
    a.created_at.localeCompare(b.created_at));
}
