import type { DailyBriefing, EmailReview, TaskItem } from "../types";

const API_BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
    ...init,
  }).catch(() => {
    throw new Error("Cannot reach the local API. Check that both servers are running and try again.");
  });
  if (!response.ok) {
    throw new Error(response.status === 422
      ? "Check the input and try again."
      : "The local API is unavailable. Check that FastAPI is running and try again.");
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export const apiClient = {
  reviewEmail(body: string, signal?: AbortSignal): Promise<EmailReview> {
    return request<EmailReview>("/emails/review", {
      signal,
      method: "POST",
      body: JSON.stringify({ body }),
    });
  },
  listTasks(): Promise<TaskItem[]> {
    return request<TaskItem[]>("/tasks");
  },
  createTask(payload: {
    title: string;
    source_sentence?: string | null;
    deadline_text?: string | null;
  }): Promise<TaskItem> {
    return request<TaskItem>("/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  toggleTask(id: string, completed: boolean): Promise<TaskItem> {
    return request<TaskItem>(`/tasks/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ completed }),
    });
  },
  getTodayBriefing(localDate: string): Promise<DailyBriefing> {
    return request<DailyBriefing>(`/briefing/today?local_date=${encodeURIComponent(localDate)}`);
  },
};
