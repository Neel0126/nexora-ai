export type Category = "career" | "education" | "finance" | "work" | "promotions" | "uncertain";
export type Urgency = "high" | "medium" | "low" | "uncertain";

/** One ordered step of a task. depends_on lists earlier steps that come first. */
export interface Subtask {
  id: string;
  title: string;
  effort_minutes: number;
  depends_on: string[];
  done: boolean;
}

export interface StepSuggestion {
  steps: Subtask[];
  total_minutes: number;
}

/** A definite change of date in a new email. Nothing changes until the person accepts it. */
export interface DateChange {
  suggestion_id: string;
  task_id: string;
  task_title: string;
  current_deadline_text: string | null;
  current_due_date: string | null;
  task_source_sentence: string | null;
  proposed_deadline_text: string;
  proposed_due_date: string | null;
  source_sentence: string;
}

/** What an email says about a meeting. A preview: nothing is added to a calendar. */
export interface EventPreview {
  title: string;
  date: string | null;
  start_time: string | null;
  end_time: string | null;
  time_text: string;
  location: string | null;
  participants: string[];
  source_sentence: string;
}

export interface Suggestion {
  source_type: "paste" | "email";
  source_message_id: string;
  suggestion_id: string;
  title: string;
  source_sentence: string;
  deadline_text: string | null;
  /** YYYY-MM-DD when the phrase was clear. null means the user must confirm a date. */
  due_date?: string | null;
  category?: Category;
  urgency?: Urgency;
}

export interface EmailReview {
  summary: string;
  suggestions: Suggestion[];
  method: string;
  fallback_reason?: "consent_required" | "provider_failed" | null;
  date_changes?: DateChange[];
  event?: EventPreview | null;
  /** Suggestions the person rejected earlier, so they start out rejected. */
  rejected_ids?: string[];
}

export interface AuthUser {
  id: string;
  email: string;
  name: string;
}

export interface AuthStatus {
  mode: "local" | "dev" | "google";
  google_oauth: { configured: boolean };
  dev_test_users: string[];
}

export interface GmailStatus {
  available: boolean;
  connected: boolean;
  scope: string;
}

export interface InboxSummary {
  id: string;
  sender: string;
  subject: string;
  snippet: string;
  received_at: string;
  source: string;
}

export interface InboxMessage extends InboxSummary {
  body: string;
}

export interface TaskItem {
  id: string;
  source_type: "manual" | "paste" | "email";
  source_message_id: string | null;
  suggestion_id: string | null;
  title: string;
  source_sentence: string | null;
  deadline_text: string | null;
  due_date?: string | null;
  /** A time block the person chose (ISO with offset), and the Google Calendar event if they added one. */
  scheduled_start?: string | null;
  scheduled_end?: string | null;
  calendar_event_id?: string | null;
  category?: Category;
  urgency?: Urgency;
  subtasks?: Subtask[];
  needs_deadline_review: boolean;
  completed: boolean;
  created_at: string;
}

export interface CalendarEventSummary {
  id: string;
  title: string;
  start_iso: string;
  end_iso: string;
  is_all_day: boolean;
}

export interface FreeSlot {
  start_iso: string;
  end_iso: string;
  minutes: number;
}

/** not_connected: no calendar. sample: synthetic events for a test user. connected: the user's own Google Calendar.
 *  reconnect_required / unavailable: Calendar failed, the tasks are still returned. */
export type CalendarStatusValue = "not_connected" | "sample" | "connected" | "reconnect_required" | "unavailable";

/** A short morning summary written by plain rules on the server. No AI model is involved. */
export interface BriefingSummary {
  lines: string[];
  next_event?: CalendarEventSummary | null;
  best_slot?: FreeSlot | null;
  focus?: TaskItem[];
}

/** The optional Gemini-written summary. `summary` is null when the local summary should stay. */
export interface AiBriefingSummary {
  summary: string | null;
  source: "gemini" | "local";
  fallback_reason?: "consent_required" | "not_available" | "provider_failed" | null;
}

export interface DailyBriefing {
  local_date: string;
  headline: string;
  events: CalendarEventSummary[];
  tasks: TaskItem[];
  calendar_status?: CalendarStatusValue;
  free_slots?: FreeSlot[];
  overdue?: TaskItem[];
  due_today?: TaskItem[];
  needs_date?: TaskItem[];
  scheduled?: TaskItem[];
  summary?: BriefingSummary;
  workload?: Workload;
  conflicts?: Conflict[];
  warnings: string[];
}

export interface WorkloadItem { task_id: string; title: string; minutes: number }

/** Today's work against today's free time. shortfall_minutes is how much does not fit. */
export interface Workload {
  work_minutes: number;
  free_minutes: number;
  shortfall_minutes: number;
  spare_minutes: number;
  basis: "calendar" | "assumed";
  items: WorkloadItem[];
}

export interface Conflict {
  task_id: string;
  task_title: string;
  other_kind: "event" | "task";
  other_title: string;
  other_task_id?: string | null;
  overlap_minutes: number;
  start_iso: string;
  end_iso: string;
}

export interface PlanSource { kind: "task" | "calendar"; label: string; task_id?: string | null; message_id?: string | null }
export interface PlanEntry {
  kind: "event" | "task_block" | "suggested";
  title: string;
  start_iso: string;
  end_iso: string;
  minutes: number;
  reason: string;
  source: PlanSource;
}
export interface PlanUnplaced { title: string; minutes: number; reason: string; source: PlanSource }
export interface PlanSourceStatus {
  name: "calendar" | "tasks";
  status: "ok" | "sample" | "unavailable" | "not_connected" | "reconnect_required";
  message?: string | null;
}
export interface DayPlan {
  local_date: string;
  time_zone: string;
  generated_at: string;
  narrative: string;
  narrative_source: "gemini" | "template";
  fallback_reason?: "consent_required" | "not_available" | "provider_failed" | null;
  entries: PlanEntry[];
  unplaced: PlanUnplaced[];
  workload: Workload;
  conflicts: Conflict[];
  sources: PlanSourceStatus[];
  warnings: string[];
}

export interface ActivityEvent {
  id: string;
  at: string;
  kind: string;
  detail: Record<string, string | number | boolean | string[]>;
}

export interface CalendarStatus {
  available: boolean;
  connected: boolean;
  scope: string;
  sample: boolean;
}

/** Permission to add task events to a separate Nexora tasks calendar. Separate from reading the calendar. */
export interface CalendarWriteStatus {
  available: boolean;
  connected: boolean;
  scope: string;
  sample: boolean;
}

export interface AccountSummary {
  email: string;
  task_count: number;
  gmail_connected: boolean;
  calendar_connected?: boolean;
  calendar_write_connected?: boolean;
  external_ai_available: boolean;
  storage: string;
}

export interface DeleteDataResult {
  tasks_deleted: number;
  gmail_disconnected: boolean;
  gmail_revoked: boolean;
  calendar_disconnected?: boolean;
  calendar_revoked?: boolean;
  calendar_write_disconnected?: boolean;
  calendar_write_revoked?: boolean;
  task_calendar_removed?: boolean;
  signed_out: boolean;
}

export interface TaskChanges {
  title?: string;
  deadline_text?: string | null;
  due_date?: string | null;
  completed?: boolean;
  /** Set or cleared together. */
  scheduled_start?: string | null;
  scheduled_end?: string | null;
  category?: Category;
  urgency?: Urgency;
  subtasks?: Subtask[];
}
