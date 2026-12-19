export type AppRoute = "review" | "schedule" | "month" | "settings";

export const APP_ROUTES: Array<{ id: AppRoute; label: string }> = [
  { id: "schedule", label: "Daily briefing" },
  { id: "review", label: "Inbox" },
  { id: "month", label: "Calendar" },
  { id: "settings", label: "Settings" },
];

/** The address fragment for each page, so a refresh or a bookmark opens the same page. */
export const LIST_HASH = "#tasks";
const HASHES: Record<AppRoute, string> = {
  review: "#inbox", schedule: "#briefing", month: "#calendar", settings: "#settings",
};

export const hashForRoute = (route: AppRoute): string => HASHES[route];

/** The page an address fragment names. Anything unknown, or no fragment at all, opens the Daily briefing, the first page. */
export function routeFromHash(hash: string): AppRoute {
  if (hash.toLowerCase() === LIST_HASH) return "month"; // the old My tasks address now opens the Calendar's list
  const found = (Object.keys(HASHES) as AppRoute[]).find(route => HASHES[route] === hash.toLowerCase());
  return found ?? "schedule";
}

/** The Calendar page has a list and a month view. #tasks opens the list, #calendar the month. */
export type TaskView = "list" | "month";
export const viewFromHash = (hash: string): TaskView => (hash.toLowerCase() === LIST_HASH ? "list" : "month");
export const hashForView = (view: TaskView): string => (view === "list" ? LIST_HASH : HASHES.month);
