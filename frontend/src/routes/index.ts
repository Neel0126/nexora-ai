export type AppRoute = "review" | "schedule" | "today" | "settings";

export const APP_ROUTES: Array<{ id: AppRoute; label: string }> = [
  { id: "review", label: "Email review" },
  { id: "schedule", label: "Daily briefing" },
  { id: "today", label: "My tasks" },
  { id: "settings", label: "Settings" },
];
