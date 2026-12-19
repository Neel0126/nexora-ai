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

export interface DailyBriefing {
  local_date: string;
  headline: string;
  events: CalendarEventSummary[];
  tasks: TaskItem[];
  warnings: string[];
}

export interface AccountSummary {
  email: string;
  task_count: number;
  gmail_connected: boolean;
  external_ai_available: boolean;
  storage: string;
}

export interface DeleteDataResult {
  tasks_deleted: number;
  gmail_disconnected: boolean;
  gmail_revoked: boolean;
  signed_out: boolean;
}

export interface TaskChanges {
  title?: string;
  deadline_text?: string | null;
  due_date?: string | null;
  completed?: boolean;
}
