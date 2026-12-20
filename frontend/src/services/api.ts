import type { AccountSummary, ActivityEvent, DayPlan, StepSuggestion, AiBriefingSummary, CalendarEventSummary, CalendarStatus, CalendarWriteStatus, AuthStatus, AuthUser, DailyBriefing, DeleteDataResult, EmailReview, GmailStatus, InboxMessage, InboxSummary, Suggestion, TaskChanges, TaskItem } from "../types";

const API_BASE = "/api/v1";

type Listener = () => void;
const unauthorizedListeners = new Set<Listener>();

/** Called when a protected request returns 401, so the app can return to sign-in. */
export function onUnauthorized(listener: Listener): () => void {
  unauthorizedListeners.add(listener);
  return () => { unauthorizedListeners.delete(listener); };
}

/** Gmail permission expired or was revoked. The UI shows a Reconnect action. */
export class GmailReconnectError extends Error {
  constructor() {
    super("Gmail permission has expired. Reconnect Gmail to continue.");
  }
}

export type RangeStatus = "ok" | "not_connected" | "reconnect_required" | "unavailable";

/** The browser's IANA zone (for example Asia/Kolkata). Undefined lets the server use its default. */
export function browserTimeZone(): string | undefined {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || undefined;
  } catch {
    return undefined;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const timeout = AbortSignal.timeout(15000);
  const signal = init.signal ? AbortSignal.any([init.signal, timeout]) : timeout;
  let response: Response;
  try {
    response = await fetch(API_BASE + path, {
      ...init,
      headers: init.body ? { "Content-Type": "application/json" } : undefined,
      cache: "no-store",
      signal,
    });
  } catch {
    throw new Error(timeout.aborted ? "Request timed out. Try again." : "Cannot reach the local API. Check both servers and retry.");
  }
  if (response.status === 401 && !path.startsWith("/auth/")) {
    unauthorizedListeners.forEach(listener => listener());
    throw new Error("Your session ended. Sign in again.");
  }
  if (response.status === 401) throw new Error("Not signed in.");
  if (response.status === 403) throw new Error("That account is not allowed to use this test build.");
  if (response.status === 409) {
    const detail = await response.json().then(body => body?.detail, () => null);
    if (detail === "gmail_reconnect_required") throw new GmailReconnectError();
    const calendarProblems: Record<string, string> = {
      calendar_reconnect_required: "Google no longer lets Nexora add events. Allow it again in Settings.",
      calendar_write_not_connected: "Allow Nexora to add events in Settings first.",
      remove_from_calendar_first: "Remove the event from Google Calendar first, then take off the time.",
      schedule_required: "Give the task a time first.",
    };
    if (typeof detail === "string" && calendarProblems[detail]) throw new Error(calendarProblems[detail]);
  }
  if (response.status === 429) throw new Error("Too many requests. Wait a minute and try again.");
  if (response.status === 502) {
    const detail = await response.json().then(body => body?.detail, () => null);
    throw new Error(detail === "calendar_unavailable"
      ? "Calendar is unavailable right now. Try again in a moment."
      : "Gmail is unavailable right now. Try again in a moment.");
  }
  if (response.status === 503) {
    const detail = await response.json().then(body => body?.detail, () => null);
    if (detail === "storage_unavailable") {
      throw new Error("Your tasks could not be saved or loaded right now. Nothing was lost. Try again in a moment.");
    }
  }
  if (response.status === 422) throw new Error("Check the input and try again.");
  if (!response.ok) throw new Error("The local API is unavailable. Try again.");
  if (response.status === 204) return undefined as T;
  try {
    return await response.json() as T;
  } catch {
    throw new Error("The API returned an unreadable response. Try again.");
  }
}

function suggestionRef(item: Suggestion) {
  return { source_type: item.source_type, source_message_id: item.source_message_id,
    suggestion_id: item.suggestion_id, title: item.title };
}

export const apiClient = {
  getAuthStatus(signal?: AbortSignal) {
    return request<AuthStatus>("/auth/status", { signal });
  },
  /** Resolves to null when nobody is signed in. */
  async getSession(signal?: AbortSignal): Promise<AuthUser | null> {
    try {
      const result = await request<{ user: AuthUser }>("/auth/session", { signal });
      return result?.user?.id ? result.user : null;
    } catch (err) {
      if (err instanceof Error && err.message === "Not signed in.") return null;
      throw err;
    }
  },
  async devLogin(email: string): Promise<AuthUser> {
    return (await request<{ user: AuthUser }>("/auth/dev/login", { method: "POST", body: JSON.stringify({ email }) })).user;
  },
  async logout(): Promise<void> {
    // Sign-out succeeds even if the session is already gone, so a network error is the only failure.
    await fetch(API_BASE + "/auth/logout", { method: "POST", cache: "no-store" });
  },
  getGmailStatus(signal?: AbortSignal) {
    return request<GmailStatus>("/auth/gmail/status", { signal });
  },
  disconnectGmail() {
    return request<{ connected: boolean; revoked: boolean }>("/auth/gmail/disconnect", { method: "POST" });
  },
  listInbox(signal?: AbortSignal) {
    return request<InboxSummary[]>("/inbox/messages", { signal });
  },
  getInboxMessage(id: string, signal?: AbortSignal) {
    return request<InboxMessage>("/inbox/messages/" + encodeURIComponent(id), { signal });
  },
  async reviewEmail(
    body: string, signal: AbortSignal, sourceMessageId?: string, sourceType?: "email",
    options: { receivedAt?: string; externalConsent?: boolean; sender?: string; subject?: string } = {},
  ): Promise<EmailReview> {
    const result = await request<EmailReview>("/emails/review", {
      signal,
      method: "POST",
      body: JSON.stringify({
        body, source_message_id: sourceMessageId, source_type: sourceType,
        // Dates such as "tomorrow" resolve against when the message arrived, in the user's zone.
        received_at: options.receivedAt, time_zone: browserTimeZone(),
        external_processing_consent: options.externalConsent === true,
        // Used only to name participants in an event preview. The server does not keep either.
        sender: options.sender, subject: options.subject,
      }),
    });
    if (!Array.isArray(result?.suggestions) || typeof result.summary !== "string" ||
        result.suggestions.some(item => !item?.suggestion_id || !item.source_message_id ||
          typeof item.title !== "string" || typeof item.source_sentence !== "string" ||
          (item.deadline_text !== null && typeof item.deadline_text !== "string"))) {
      throw new Error("Unexpected review format. Check the API version.");
    }
    return result;
  },
  listTasks(signal?: AbortSignal) {
    return request<TaskItem[]>("/tasks", { signal });
  },
  createTask(payload: Suggestion) {
    return request<TaskItem>("/tasks", { method: "POST", body: JSON.stringify(payload) });
  },
  updateTask(id: string, changes: TaskChanges) {
    return request<TaskItem>("/tasks/" + encodeURIComponent(id), { method: "PATCH", body: JSON.stringify(changes) });
  },
  deleteTask(id: string) {
    return request<void>("/tasks/" + encodeURIComponent(id), { method: "DELETE" });
  },
  /** Remembers that this suggestion was rejected, so it stays rejected and never counts toward the day. */
  rejectSuggestion(item: Suggestion) {
    return request<{ rejected: boolean; task_id: string | null }>("/suggestions/reject", { method: "POST", body: JSON.stringify(suggestionRef(item)) });
  },
  unrejectSuggestion(item: Suggestion) {
    return request<{ rejected: boolean }>("/suggestions/unreject", { method: "POST", body: JSON.stringify(suggestionRef(item)) });
  },
  /** Ordered steps with effort and dependencies. A preview: nothing is saved. */
  suggestSteps(taskId: string) {
    return request<StepSuggestion>("/tasks/" + encodeURIComponent(taskId) + "/subtasks/suggest", { method: "POST" });
  },
  saveSteps(taskId: string, selected: string[]) {
    return request<TaskItem>("/tasks/" + encodeURIComponent(taskId) + "/subtasks", { method: "PUT", body: JSON.stringify({ selected }) });
  },
  setSteps(taskId: string, subtasks: TaskItem["subtasks"]) {
    return this.updateTask(taskId, { subtasks });
  },
  getActivity(signal?: AbortSignal) {
    return request<{ events: ActivityEvent[] }>("/activity?limit=100", { signal });
  },
  /** Records that an AI option was switched on or off. Failure is ignored: the choice itself is kept locally. */
  async recordConsent(scope: "email_review" | "daily_summary", granted: boolean): Promise<void> {
    try {
      await request<void>("/activity/consent", { method: "POST", body: JSON.stringify({ scope, granted }) });
    } catch {
      // The history is a convenience. Never block the switch on it.
    }
  },
  /** Plan my day. Gemini writes only the opening paragraph, and only when consent is true. */
  getDayPlan(localDate: string, consent: boolean, signal?: AbortSignal) {
    const zone = browserTimeZone();
    return request<DayPlan>("/briefing/plan?local_date=" + encodeURIComponent(localDate)
      + (zone ? "&time_zone=" + encodeURIComponent(zone) : ""),
    { signal, method: "POST", body: JSON.stringify({ external_processing_consent: consent === true }) });
  },
  getAccountSummary(signal?: AbortSignal) {
    return request<AccountSummary>("/account/summary", { signal });
  },
  deleteAccountData() {
    return request<DeleteDataResult>("/account/data", { method: "DELETE" });
  },
  toggleTask(id: string, completed: boolean) {
    return request<TaskItem>("/tasks/" + encodeURIComponent(id), {
      method: "PATCH",
      body: JSON.stringify({ completed }),
    });
  },
  getTodayBriefing(localDate: string, signal?: AbortSignal) {
    const zone = browserTimeZone();
    return request<DailyBriefing>("/briefing/today?local_date=" + encodeURIComponent(localDate)
      + (zone ? "&time_zone=" + encodeURIComponent(zone) : ""), { signal });
  },
  /** Asks Gemini to write today's summary. Sends titles and times only, and only with the person's consent. */
  getBriefingAiSummary(localDate: string, consent: boolean, signal?: AbortSignal) {
    const zone = browserTimeZone();
    return request<AiBriefingSummary>("/briefing/ai-summary?local_date=" + encodeURIComponent(localDate)
      + (zone ? "&time_zone=" + encodeURIComponent(zone) : ""),
    { signal, method: "POST", body: JSON.stringify({ external_processing_consent: consent === true }) });
  },
  /** Sets the task's time block. Nothing is sent to Google. */
  setTaskSchedule(id: string, start: string, end: string) {
    return this.updateTask(id, { scheduled_start: start, scheduled_end: end });
  },
  clearTaskSchedule(id: string) {
    return this.updateTask(id, { scheduled_start: null, scheduled_end: null });
  },
  /** Adds the task's time block to the Nexora tasks calendar, or updates the event already there. */
  addTaskToCalendar(id: string) {
    const zone = browserTimeZone();
    return request<TaskItem>("/tasks/" + encodeURIComponent(id) + "/calendar" + (zone ? "?time_zone=" + encodeURIComponent(zone) : ""), { method: "PUT" });
  },
  removeTaskFromCalendar(id: string) {
    return request<TaskItem>("/tasks/" + encodeURIComponent(id) + "/calendar", { method: "DELETE" });
  },
  getCalendarWriteStatus(signal?: AbortSignal) {
    return request<CalendarWriteStatus>("/auth/calendar-write/status", { signal });
  },
  disconnectCalendarWrite() {
    return request<{ connected: boolean; revoked: boolean }>("/auth/calendar-write/disconnect", { method: "POST" });
  },
  /** Read-only Google Calendar events for the days a month grid shows. A calendar problem is a status, not an error,
   *  so the tasks around it still show. */
  async getCalendarRange(first: string, last: string, signal?: AbortSignal): Promise<{ status: RangeStatus; events: CalendarEventSummary[] }> {
    const zone = browserTimeZone();
    let response: Response;
    try {
      response = await fetch(API_BASE + "/calendar/range?first=" + first + "&last=" + last + (zone ? "&time_zone=" + encodeURIComponent(zone) : ""),
        { cache: "no-store", signal });
    } catch {
      if (signal?.aborted) throw new DOMException("aborted", "AbortError");
      return { status: "unavailable", events: [] };
    }
    if (response.status === 401) { unauthorizedListeners.forEach(listener => listener()); return { status: "unavailable", events: [] }; }
    if (response.status === 503) return { status: "not_connected", events: [] };
    if (response.status === 409) return { status: "reconnect_required", events: [] };
    if (!response.ok) return { status: "unavailable", events: [] };
    try {
      const events = await response.json();
      return Array.isArray(events) ? { status: "ok", events } : { status: "unavailable", events: [] };
    } catch {
      return { status: "unavailable", events: [] };
    }
  },
  getCalendarStatus(signal?: AbortSignal) {
    return request<CalendarStatus>("/auth/calendar/status", { signal });
  },
  disconnectCalendar() {
    return request<{ connected: boolean; revoked: boolean }>("/auth/calendar/disconnect", { method: "POST" });
  },
};
