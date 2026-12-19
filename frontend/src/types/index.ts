export interface Suggestion {
  source_type: "paste" | "email";
  source_message_id: string;
  suggestion_id: string;
  title: string;
  source_sentence: string;
  deadline_text: string | null;
  /** YYYY-MM-DD when the phrase was clear. null means the user must confirm a date. */
  due_date?: string | null;
}

export interface EmailReview {
  summary: string;
  suggestions: Suggestion[];
  method: string;
  fallback_reason?: "consent_required" | "provider_failed" | null;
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
  warnings: string[];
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
}
