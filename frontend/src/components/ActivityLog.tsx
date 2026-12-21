import { useCallback, useEffect, useState } from "react";
import { History, RefreshCw } from "lucide-react";
import { Button } from "./ui";
import { apiClient } from "../services/api";
import { describeActivity } from "../services/insights";
import type { ActivityEvent } from "../types";

function when(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

/** What Nexora read, what you agreed to and what changed. No email text, no tokens. */
export function ActivityLog() {
  const [events, setEvents] = useState<ActivityEvent[] | null>(null);
  const [error, setError] = useState(false);

  const load = useCallback(async (signal?: AbortSignal) => {
    setError(false);
    try {
      const result = await apiClient.getActivity(signal);
      if (!signal?.aborted) setEvents(result.events);
    } catch {
      if (!signal?.aborted) setError(true);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  return (
    <section className="panel" aria-label="Activity history">
      <div className="panel-heading">
        <h2 className="heading"><span className="tile"><History /></span>Activity history</h2>
        <Button variant="ghost" size="sm" icon={<RefreshCw />} onClick={() => void load()}>Refresh</Button>
      </div>
      <p className="text-sm text-muted">What Nexora read, what you allowed and what changed. It never lists email text, passwords or access tokens, and
        it is removed when you delete your data. It is kept in memory, so it also clears when the server restarts.</p>
      {error && <p role="alert" className="text-sm text-red-700 mt-3">Could not load the history. Try Refresh.</p>}
      {events && events.length === 0 && <p className="text-sm text-muted mt-3">Nothing yet.</p>}
      {events && events.length > 0 && (
        <ul className="history mt-3" aria-label="Recent activity">
          {events.map(event => (
            <li key={event.id}><span className="text-muted">{when(event.at)}</span><span>{describeActivity(event)}</span></li>
          ))}
        </ul>
      )}
    </section>
  );
}
