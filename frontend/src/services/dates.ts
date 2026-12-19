/** "Fri, 18 Dec" for a YYYY-MM-DD date. Parsed as a calendar date, so the zone never shifts it. */
export function formatDueDate(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
}
