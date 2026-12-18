import { createContext, useContext, useEffect, useState, type ReactNode, type Dispatch, type SetStateAction } from "react";
import { apiClient } from "../services/api";
import type { TaskItem } from "../types";

interface AppState {
  tasks: TaskItem[];
  setTasks: Dispatch<SetStateAction<TaskItem[]>>;
}

const AppStoreContext = createContext<AppState | null>(null);

export function AppStoreProvider({ children }: { children: ReactNode }) {
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  useEffect(() => {
    let active = true;
    apiClient.listTasks().then(saved => {
      if (active) setTasks(current => current.length ? current : saved);
    }).catch(() => {
      // My tasks retries on navigation and reports sync errors there.
    });
    return () => { active = false; };
  }, []);
  return (
    <AppStoreContext.Provider value={{ tasks, setTasks }}>
      {children}
    </AppStoreContext.Provider>
  );
}

export function useAppStore(): AppState {
  const context = useContext(AppStoreContext);
  if (!context) {
    throw new Error("useAppStore must be used inside AppStoreProvider");
  }
  return context;
}
