import { useEffect, useState } from "react";
import { CalendarPlus, Unplug } from "lucide-react";
import { Button, ButtonLink } from "./ui";
import { apiClient } from "../services/api";
import { useAuth } from "../store/authStore";
import type { CalendarWriteStatus } from "../types";

/** The permission to add task events. Off until the person turns it on, and separate from reading Gmail or Calendar. */
export function CalendarWritePanel({ onChange }: { onChange?: () => void }) {
  const { status, error } = useAuth();
  const [state, setState] = useState<CalendarWriteStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    apiClient.getCalendarWriteStatus(controller.signal).then(setState).catch(() => {});
    return () => controller.abort();
  }, []);

  async function disconnect() {
    setBusy(true);
    setProblem(null);
    try {
      const result = await apiClient.disconnectCalendarWrite();
      setState(current => (current ? { ...current, connected: false } : current));
      setNotice(result.revoked
        ? "Adding events is turned off and the permission was revoked at Google. Events already added stay in your Nexora tasks calendar until you remove them there."
        : "Adding events is turned off here. Google could not be reached to revoke it; you can also remove Nexora at myaccount.google.com/permissions. Events already added stay in your Nexora tasks calendar.");
      onChange?.();
    } catch (err) {
      setProblem(err instanceof Error ? err.message : "Could not turn it off. Try again.");
    } finally {
      setBusy(false);
    }
  }

  if (!state) return null;
  const google = status?.mode === "google";
  return (
    <section className="panel mt-6 flex flex-wrap items-center gap-3" aria-label="Adding events to Google Calendar">
      <CalendarPlus size={18} className="shrink-0" />
      {!google && (
        <p className="text-sm text-muted">
          {state.sample ? "Test users can try adding events. They go to a labelled sample calendar and nothing is sent to Google." : "Adding events needs Google sign-in."}
        </p>
      )}
      {google && !state.available && <p className="text-sm text-muted">Adding events is not set up on this server.</p>}
      {google && state.available && state.connected && (
        <>
          <p className="text-sm">
            Adding events is allowed. Nexora adds an event only when you press <strong>Add to Google Calendar</strong> on a task, and only to a separate
            calendar called <strong>Nexora tasks</strong>. It cannot see or change your other calendars.
          </p>
          <Button variant="quiet" size="sm" className="ml-auto" loading={busy} icon={<Unplug />} onClick={() => void disconnect()}>Turn off</Button>
        </>
      )}
      {google && state.available && !state.connected && (
        <>
          <p className="text-sm text-muted">
            Optional. Let Nexora put a task's time block on Google Calendar when you press a button. Events go to a separate calendar called
            Nexora tasks and carry only the task title and time, never the email. Google will ask you to allow it.
          </p>
          <ButtonLink variant="primary" size="sm" className="ml-auto" href="/api/v1/auth/calendar-write/connect">Allow adding events</ButtonLink>
        </>
      )}
      {notice && <p role="status" className="basis-full text-sm text-muted">{notice}</p>}
      {(problem || error) && <p role="alert" className="basis-full text-sm text-red-700">{problem || error}</p>}
    </section>
  );
}
