export interface Suggestion {
  title: string;
  source_sentence: string;
  deadline_text: string | null;
}

export interface EmailReview {
  summary: string;
  suggestions: Suggestion[];
  method: string;
}

export interface TaskItem {
  id: string;
  title: string;
  source_sentence: string | null;
  deadline_text: string | null;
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
