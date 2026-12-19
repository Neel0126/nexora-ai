import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { apiClient } from "../services/api";
import type { TaskItem } from "../types";

interface AppState {
  tasks: TaskItem[];
  putTask: (task: TaskItem) => void;
  removeTask: (id: string) => void;
  refresh: (signal: AbortSignal, localDate?: string) => Promise<void>;
}

const AppStoreContext = createContext<AppState | null>(null);

export function AppStoreProvider({ children }: { children: ReactNode }) {
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const revision = useRef(0);

  const putTask = useCallback((task: TaskItem) => {
    revision.current++;
    setTasks(current => current.some(t => t.id === task.id)
      ? current.map(t => t.id === task.id ? task : t)
      : [...current, task]);
  }, []);

  const removeTask = useCallback((id: string) => {
    revision.current++;
    setTasks(current => current.filter(t => t.id !== id));
  }, []);

  const refresh = useCallback(async (signal: AbortSignal, localDate?: string) => {
    const id = ++revision.current;
    const items = localDate
      ? (await apiClient.getTodayBriefing(localDate, signal)).tasks
      : await apiClient.listTasks(signal);
    if (!Array.isArray(items) || items.some(item => !item?.id || typeof item.title !== "string")) {
      throw new Error("Invalid task list");
    }
    if (id === revision.current && !signal.aborted) setTasks(items);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    // A failed startup prefetch is retried with visible feedback on the Calendar page.
    void refresh(controller.signal).catch(() => {});
    return () => controller.abort();
  }, [refresh]);

  return (
    <AppStoreContext.Provider value={{ tasks, putTask, removeTask, refresh }}>
      {children}
    </AppStoreContext.Provider>
  );
}

export function useAppStore(): AppState {
  const context = useContext(AppStoreContext);
  if (!context) throw new Error("useAppStore must be used inside AppStoreProvider");
  return context;
}
