import { useEffect, useState } from "react";
import { CalendarDays, LoaderCircle, Unplug } from "lucide-react";
import { apiClient } from "../services/api";
import { useAuth } from "../store/authStore";
import type { CalendarStatus } from "../types";

/** Read-only Google Calendar connection. Separate from Gmail, so either can be used or removed alone. */
export function CalendarPanel({ onChange }: { onChange?: () => void }) {
  const { status, error } = useAuth();
  const [calendar, setCalendar] = useState<CalendarStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    apiClient.getCalendarStatus(controller.signal).then(setCalendar).catch(() => {});
    return () => controller.abort();
  }, []);

  async function disconnect() {
    setBusy(true);
    setProblem(null);
    try {
      const result = await apiClient.disconnectCalendar();
      setCalendar(current => (current ? { ...current, connected: false } : current));
      setNotice(result.revoked
        ? "Calendar disconnected and access revoked at Google."
        : "Calendar disconnected here. Google could not be reached to revoke it; you can also remove Nexora at myaccount.google.com/permissions.");
      onChange?.();
    } catch (err) {
      setProblem(err instanceof Error ? err.message : "Could not disconnect. Try again.");
    } finally {
      setBusy(false);
    }
  }

  if (!calendar) return null;
  const google = status?.mode === "google";
  return (
    <section className="panel mt-6 flex flex-wrap items-center gap-3" aria-label="Calendar connection">
      <CalendarDays size={18} className="shrink-0" />
      {!google && (
        <p className="text-sm text-muted">
          {calendar.sample ? "Test users see sample events, clearly labelled. Real calendars connect with Google sign-in." : "Calendar needs Google sign-in."}
        </p>
      )}
      {google && !calendar.available && <p className="text-sm text-muted">Calendar is not set up on this server.</p>}
      {google && calendar.available && calendar.connected && (
        <>
          <p className="text-sm">Calendar connected (read-only). Nexora never creates, changes or deletes events.</p>
          <button className="ml-auto flex items-center gap-1.5 text-[13px] font-medium text-muted hover:text-red-600"
            disabled={busy} onClick={() => void disconnect()}>
            {busy ? <LoaderCircle className="animate-spin" size={15} /> : <Unplug size={15} />} Disconnect
          </button>
        </>
      )}
      {google && calendar.available && !calendar.connected && (
        <>
          <p className="text-sm text-muted">Show today's events and free time. Read-only access to your primary calendar. Event titles are only displayed, never acted on.</p>
          <a className="primary ml-auto" href="/api/v1/auth/calendar/connect">Connect Calendar</a>
        </>
      )}
      {notice && <p role="status" className="basis-full text-sm text-muted">{notice}</p>}
      {(problem || error) && <p role="alert" className="basis-full text-sm text-red-700">{problem || error}</p>}
    </section>
  );
}
