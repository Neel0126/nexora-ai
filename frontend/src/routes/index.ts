export type AppRoute = "review" | "today" | "settings";

export const APP_ROUTES: Array<{ id: AppRoute; label: string }> = [
  { id: "review", label: "Email review" },
  { id: "today", label: "My tasks" },
  { id: "settings", label: "Settings" },
];
