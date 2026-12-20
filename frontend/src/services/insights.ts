import type { ActivityEvent, Category, DateChange, EventPreview, Subtask, Urgency, Workload } from "../types";
import { formatDueDate } from "./dates.ts";

export const CATEGORIES: Array<{ value: Category; label: string }> = [
  { value: "work", label: "Work" },
  { value: "career", label: "Career" },
  { value: "education", label: "Education" },
  { value: "finance", label: "Finance" },
  { value: "promotions", label: "Promotions" },
  { value: "uncertain", label: "Not sure" },
];

export const URGENCIES: Array<{ value: Urgency; label: string }> = [
  { value: "high", label: "Urgent" },
  { value: "medium", label: "Soon" },
  { value: "low", label: "Not urgent" },
  { value: "uncertain", label: "Not sure" },
];

export const categoryLabel = (value: Category | undefined) => CATEGORIES.find(c => c.value === value)?.label ?? "Not sure";
export const urgencyLabel = (value: Urgency | undefined) => URGENCIES.find(u => u.value === value)?.label ?? "Not sure";

/** "45 min", "2 h", "1 h 30 min". */
export function minutesLabel(minutes: number): string {
  const m = Math.max(0, Math.round(minutes));
  const hours = Math.floor(m / 60), rest = m % 60;
  if (hours && rest) return `${hours} h ${rest} min`;
  return hours ? `${hours} h` : `${rest} min`;
}

/** One plain sentence: "3 h of work, 2 h free: 1 h short." */
export function workloadLine(load: Workload): string {
  if (load.items.length === 0) return "Nothing is due or planned today.";
  const base = `${minutesLabel(load.work_minutes)} of work, ${minutesLabel(load.free_minutes)} free`;
  return load.shortfall_minutes > 0 ? `${base}: ${minutesLabel(load.shortfall_minutes)} short.`
    : `${base}: ${minutesLabel(load.spare_minutes)} spare.`;
}

/** A step can be ticked once every step it waits for is done. */
export function stepReady(step: Subtask, steps: Subtask[]): boolean {
  return step.depends_on.every(id => steps.find(s => s.id === id)?.done !== false);
}

/** Ticking a step off, or back on. Unticking a step also unticks the steps that waited for it. */
export function toggleStep(steps: Subtask[], id: string): Subtask[] {
  const target = steps.find(s => s.id === id);
  if (!target || (!target.done && !stepReady(target, steps))) return steps;
  const undo = new Set<string>(target.done ? [id] : []);
  if (target.done) {
    for (const s of steps) if (s.depends_on.some(d => undo.has(d))) undo.add(s.id);
  }
  return steps.map(s => s.id === id ? { ...s, done: !target.done } : undo.has(s.id) ? { ...s, done: false } : s);
}

/** The date a sentence proposes, or a plain phrase when it could not be turned into a date. */
export function proposedDateLabel(change: DateChange): string {
  return change.proposed_due_date ? formatDueDate(change.proposed_due_date) : change.proposed_deadline_text;
}

export function currentDateLabel(change: DateChange): string {
  return change.current_due_date ? formatDueDate(change.current_due_date) : (change.current_deadline_text ?? "No date");
}

export function eventWhen(event: EventPreview): string {
  const day = event.date ? formatDueDate(event.date) : null;
  const time = event.start_time ? (event.end_time ? `${event.start_time}–${event.end_time}` : event.start_time) : null;
  return [day, time].filter(Boolean).join(", ") || event.time_text;
}

const FIELD_WORDS: Record<string, string> = {
  title: "title", deadline_text: "deadline", due_date: "due date", completed: "done status", scheduled_start: "planned time",
  scheduled_end: "planned time", category: "category", urgency: "urgency", subtasks: "steps",
};

const text = (v: unknown): string => typeof v === "string" ? v : "";

/** One line for the Activity history. Built only from the safe facts the server keeps. */
export function describeActivity(event: ActivityEvent): string {
  const d = event.detail ?? {};
  const title = text(d.title) ? ` “${text(d.title)}”` : "";
  switch (event.kind) {
    case "inbox_listed": return `Read your inbox list (${d.count ?? 0} messages${d.source_type === "fixture" ? ", samples" : ""}).`;
    case "message_read": return "Opened one message to read it.";
    case "email_reviewed": {
      const n = Number(d.suggestions ?? 0);
      return `Reviewed an email: ${n} ${n === 1 ? "suggestion" : "suggestions"}, checked ${d.method === "gemini" ? "by Gemini" : "locally"}.`;
    }
    case "consent_changed":
      return `${d.granted ? "Allowed" : "Stopped allowing"} Gemini for ${d.scope === "daily_summary" ? "the daily summary" : "email review"}.`;
    case "ai_summary": return "Gemini wrote the daily summary, with your permission.";
    case "plan_generated": return `Planned your day (${d.count ?? 0} items${d.method === "gemini" ? ", Gemini wrote the intro" : ""}).`;
    case "task_added": return `Added task${title}.`;
    case "task_updated": {
      const fields = Array.isArray(d.fields) ? [...new Set(d.fields.map(f => FIELD_WORDS[f] ?? f))] : [];
      return `Changed${title}${fields.length ? ": " + fields.join(", ") : ""}.`;
    }
    case "task_deleted": return `Deleted task${title}.`;
    case "suggestion_rejected": return `Rejected suggestion${title}.`;
    case "rejection_undone": return `Took back the rejection of${title || " a suggestion"}.`;
    case "steps_saved": return `Saved ${d.count ?? 0} steps for${title || " a task"}.`;
    case "disconnected": {
      const name = ({ gmail: "Gmail", calendar: "Google Calendar", calendar_write: "adding events to Google Calendar" } as Record<string, string>)[text(d.service)] ?? "a connection";
      return `Disconnected ${name} (${text(d.outcome) || "done"}).`;
    }
    default: return "Something changed.";
  }
}
