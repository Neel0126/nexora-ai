import type { Suggestion, TaskItem } from "../types";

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
