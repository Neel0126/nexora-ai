export type AppRoute = "review" | "today";

export const APP_ROUTES: Array<{ id: AppRoute; label: string }> = [
  { id: "review", label: "Email review" },
  { id: "today", label: "My tasks" },
];
