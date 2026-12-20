import type { Category, Suggestion, TaskItem, Urgency } from "../types";

export function confirmationKey(item: Suggestion | TaskItem): string {
  return JSON.stringify([item.source_type, item.source_message_id, item.suggestion_id]);
}

export function selection(items: Suggestion[], tasks: TaskItem[], excluded: string[]) {
  const saved = new Set(tasks.map(confirmationKey));
  const available = items.filter(item => !saved.has(confirmationKey(item)));
  const omitted = new Set(excluded);
  const selected = available.filter(item => !omitted.has(confirmationKey(item)));
  return { saved, available, selected };
}

// Apply successes as they arrive. On failure the next selection omits successful writes.
export async function saveSelected(items: Suggestion[], save: (item: Suggestion) => Promise<TaskItem>,
  onSaved: (task: TaskItem) => void) {
  for (const item of items) {
    const task = await save(item);
    if (!task?.id || confirmationKey(item) !== confirmationKey(task)) {
      throw new Error("Unconfirmed save");
    }
    onSaved(task);
  }
}

export interface Edit {
  title: string;
  deadline: string;
  /** YYYY-MM-DD from a date picker. Empty clears it. Undefined keeps the suggested date. */
  due?: string;
  /** Labels the person changed. Undefined keeps the suggested ones. */
  category?: Category;
  urgency?: Urgency;
}

export const TITLE_MAX = 300;
export const DEADLINE_MAX = 120;

/** Returns a message when the edit cannot be saved, otherwise null. */
export function editProblem(edit: Edit): string | null {
  const title = edit.title.trim();
  if (!title) return "A task needs a title.";
  if (Array.from(title).length > TITLE_MAX) return "The title is too long.";
  if (Array.from(edit.deadline.trim()).length > DEADLINE_MAX) return "The deadline is too long.";
  if (edit.due && !/^\d{4}-\d{2}-\d{2}$/.test(edit.due)) return "Pick a valid due date.";
  return null;
}

/** The suggestion as the user wants it saved. The confirmation key never changes, so retries stay safe. */
export function applyEdit(item: Suggestion, edit: Edit | undefined): Suggestion {
  if (!edit) return item;
  const due = edit.due === undefined ? item.due_date ?? null : edit.due || null;
  return { ...item, title: edit.title.trim(), deadline_text: edit.deadline.trim() || null, due_date: due,
    category: edit.category ?? item.category, urgency: edit.urgency ?? item.urgency };
}

/** Keys of the suggestions the server already knows were rejected. */
export function rejectedKeys(items: Suggestion[], rejectedIds: string[] | undefined): string[] {
  const ids = new Set(rejectedIds ?? []);
  return items.filter(item => ids.has(item.suggestion_id)).map(confirmationKey);
}
