export type AppRoute = "review" | "schedule" | "month" | "today" | "settings";

export const APP_ROUTES: Array<{ id: AppRoute; label: string }> = [
  { id: "review", label: "Inbox" },
  { id: "schedule", label: "Daily briefing" },
  { id: "month", label: "Calendar" },
  { id: "today", label: "My tasks" },
  { id: "settings", label: "Settings" },
];

/** The address fragment for each page, so a refresh or a bookmark opens the same page. */
const HASHES: Record<AppRoute, string> = {
  review: "#inbox", schedule: "#briefing", month: "#calendar", today: "#tasks", settings: "#settings",
};

export const hashForRoute = (route: AppRoute): string => HASHES[route];

/** The page an address fragment names. Anything unknown opens the Inbox. */
export function routeFromHash(hash: string): AppRoute {
  const found = (Object.keys(HASHES) as AppRoute[]).find(route => HASHES[route] === hash.toLowerCase());
  return found ?? "review";
}
