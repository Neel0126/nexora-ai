/** "Fri, 18 Dec" for a YYYY-MM-DD date. Parsed as a calendar date, so the zone never shifts it. */
export function formatDueDate(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
}

/** "Priya Shah <priya@example.com>" becomes "Priya Shah". Falls back to the raw sender. */
export function senderName(sender: string): string {
  const name = sender.replace(/<[^>]*>/g, "").replace(/["']/g, "").trim();
  return name || sender.trim();
}

/** Short time for an inbox row: the clock time for today, otherwise the day (with the year if it is not this one). */
export function formatReceived(iso: string, now: Date = new Date()): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  if (date.toDateString() === now.toDateString()) {
    return date.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
  }
  const sameYear = date.getFullYear() === now.getFullYear();
  return date.toLocaleDateString("en-IN", sameYear ? { day: "numeric", month: "short" } : { day: "numeric", month: "short", year: "numeric" });
}
