export type AppRoute = "review" | "schedule" | "month" | "today" | "settings";

export const APP_ROUTES: Array<{ id: AppRoute; label: string }> = [
  { id: "review", label: "Inbox" },
  { id: "schedule", label: "Daily briefing" },
  { id: "month", label: "Calendar" },
  { id: "today", label: "My tasks" },
  { id: "settings", label: "Settings" },
];
