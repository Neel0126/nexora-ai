import type { CalendarEventSummary, CalendarStatusValue, DailyBriefing, TaskItem } from "../types";

/** YYYY-MM-DD for the user's own calendar day, not the UTC day. */
export function localDateString(now: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

/** "10:00–10:30" for a timed event, "All day" for a date-only one. Events are shown in the user's own zone. */
export function eventTimeLabel(event: CalendarEventSummary): string {
  if (event.is_all_day) return "All day";
  const fmt = (iso: string) => {
    const date = new Date(iso);
    return Number.isNaN(date.getTime()) ? "?" : date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false });
  };
  return `${fmt(event.start_iso)}–${fmt(event.end_iso)}`;
}

export function slotLabel(slot: { start_iso: string; end_iso: string; minutes: number }): string {
  const hours = Math.floor(slot.minutes / 60), minutes = slot.minutes % 60;
  const length = [hours ? `${hours} h` : "", minutes ? `${minutes} min` : ""].filter(Boolean).join(" ");
  return `${eventTimeLabel({ id: "", title: "", is_all_day: false, start_iso: slot.start_iso, end_iso: slot.end_iso })} · ${length}`;
}

/** What to tell the user about the calendar. null when nothing needs saying. */
export function calendarNotice(status: CalendarStatusValue | undefined): { text: string; action: "connect" | "reconnect" | null } | null {
  switch (status) {
    case "sample": return { text: "These events are samples for a test user, not a real calendar.", action: null };
    case "reconnect_required": return { text: "Calendar access expired. Your tasks are shown without it.", action: "reconnect" };
    case "unavailable": return { text: "Calendar could not be reached right now. Your tasks are shown without it.", action: null };
    case "not_connected": return { text: "Calendar is not connected. Connect it in Settings to see your day.", action: "connect" };
    default: return null;
  }
}

/** Open tasks in the order the Today view shows them, with each task in only one group. */
export function groupTasks(briefing: Pick<DailyBriefing, "overdue" | "due_today" | "needs_date">) {
  const seen = new Set<string>();
  const once = (items: TaskItem[] = []) => items.filter(task => !seen.has(task.id) && !!seen.add(task.id));
  return { overdue: once(briefing.overdue), dueToday: once(briefing.due_today), needsDate: once(briefing.needs_date) };
}

/** The lines of the morning summary. An older server without a summary falls back to its headline. */
export function summaryLines(briefing: Pick<DailyBriefing, "summary" | "headline">): string[] {
  const lines = briefing.summary?.lines?.filter(line => typeof line === "string" && line.trim());
  if (lines?.length) return lines;
  return briefing.headline ? [briefing.headline] : [];
}

export interface TimelineItem {
  id: string;
  kind: "event" | "task";
  title: string;
  /** "10:00–10:30" or "All day" */
  label: string;
  allDay: boolean;
  /** Minutes since midnight in the viewer's zone, used only to sort. */
  sort: number;
  onCalendar: boolean;
}

/** Today's Google events and planned Nexora tasks in one list, all-day first and then by start time.
 *  A planned task that was added to Google is shown once, as the task. */
export function dayTimeline(briefing: Pick<DailyBriefing, "events" | "scheduled">): TimelineItem[] {
  const minutes = (iso: string) => {
    const date = new Date(iso);
    return Number.isNaN(date.getTime()) ? Number.MAX_SAFE_INTEGER : date.getHours() * 60 + date.getMinutes();
  };
  const tasks: TimelineItem[] = (briefing.scheduled ?? [])
    .filter(task => task.scheduled_start && task.scheduled_end)
    .map(task => ({
      id: "task-" + task.id, kind: "task", title: task.title, allDay: false, sort: minutes(task.scheduled_start ?? ""),
      label: eventTimeLabel({ id: "", title: "", is_all_day: false, start_iso: task.scheduled_start ?? "", end_iso: task.scheduled_end ?? "" }),
      onCalendar: !!task.calendar_event_id,
    }));
  const linked = new Set((briefing.scheduled ?? []).map(task => task.calendar_event_id).filter(Boolean));
  const events: TimelineItem[] = (briefing.events ?? [])
    .filter(event => !linked.has(event.id))
    .map(event => ({
      id: "event-" + event.id, kind: "event", title: event.title, allDay: event.is_all_day,
      sort: event.is_all_day ? -1 : minutes(event.start_iso), label: eventTimeLabel(event), onCalendar: false,
    }));
  return [...events, ...tasks].sort((a, b) => a.sort - b.sort);
}
