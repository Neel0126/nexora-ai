import type { DailyBriefing, EmailReview, Suggestion, TaskItem } from "../types";

const API_BASE = "/api/v1";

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
  if (response.status === 401) throw new Error("Sign-in is unavailable. Use the local development server.");
  if (response.status === 422) throw new Error("Check the input and try again.");
  if (!response.ok) throw new Error("The local API is unavailable. Try again.");
  try {
    return await response.json() as T;
  } catch {
    throw new Error("The API returned an unreadable response. Try again.");
  }
}

export const apiClient = {
  async reviewEmail(body: string, signal: AbortSignal, sourceMessageId?: string): Promise<EmailReview> {
    const result = await request<EmailReview>("/emails/review", {
      signal,
      method: "POST",
      body: JSON.stringify({ body, source_message_id: sourceMessageId }),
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
  toggleTask(id: string, completed: boolean) {
    return request<TaskItem>("/tasks/" + encodeURIComponent(id), {
      method: "PATCH",
      body: JSON.stringify({ completed }),
    });
  },
  getTodayBriefing(localDate: string, signal?: AbortSignal) {
    return request<DailyBriefing>("/briefing/today?local_date=" + encodeURIComponent(localDate), { signal });
  },
};
