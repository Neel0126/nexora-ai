import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, ListChecks, RefreshCw, Wand2 } from "lucide-react";
import { Button } from "./ui";
import { apiClient } from "../services/api";
import { minutesLabel, workloadLine } from "../services/insights";
import type { DailyBriefing, DayPlan, PlanSource } from "../types";

const clock = (iso: string) => {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "?" : date.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false });
};

/** Plan my day: events and tasks laid out in time. Completed and rejected tasks are left out, the opening paragraph
 *  is a fixed template unless the person has allowed Gemini, and every line says where it came from. */
export function PlanPanel({ date, consent, onOpenMessage, onOpenTasks, onSettings, version }: {
  date: string;
  /** True only when the person allowed Gemini for the summary and this server can use it. */
  consent: boolean;
  onOpenMessage: (id: string) => void;
  onOpenTasks: () => void;
  onSettings: () => void;
  /** Changes when the briefing reloads, which makes a shown plan out of date. */
  version: DailyBriefing | null;
}) {
  const [plan, setPlan] = useState<DayPlan | null>(null);
  const [stale, setStale] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const first = useRef(true);

  const run = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setPlan(await apiClient.getDayPlan(date, consent));
      setStale(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not plan your day. Try again.");
    } finally {
      setLoading(false);
    }
  }, [date, consent]);

  // A plan describes the day as it was when it was made. A change to the briefing marks it out of date.
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (plan) setStale(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version]);

  function link(source: PlanSource) {
    if (source.message_id) return <button type="button" className="btn btn-text" onClick={() => onOpenMessage(source.message_id!)}>{source.label}: open the email</button>;
    if (source.kind === "task") return <button type="button" className="btn btn-text" onClick={onOpenTasks}>{source.label}: see the task</button>;
    return <span className="text-xs text-muted">{source.label}</span>;
  }

  return (
    <section className="panel" aria-label="Plan my day">
      <div className="panel-heading">
        <h2 className="heading"><span className="tile"><Wand2 /></span>Plan my day</h2>
        {plan
          ? <Button variant="secondary" size="sm" icon={<RefreshCw />} loading={loading} onClick={() => void run()}>Refresh plan</Button>
          : <Button variant="primary" size="sm" icon={<Wand2 />} loading={loading} onClick={() => void run()}>Plan my day</Button>}
      </div>
      {!plan && !error && <p className="text-sm text-muted">Lays out today’s events and open tasks in your free time. Finished and rejected tasks are left out.</p>}
      {error && <p role="alert" className="text-sm text-red-700 mt-2">{error}</p>}
      {plan && (
        <div className="mt-3 grid gap-4" aria-live="polite">
          <p className="text-xs text-muted">
            Updated {clock(plan.generated_at)}. {plan.narrative_source === "gemini" ? "Opening written by Gemini." : "Opening written from a fixed template."}
            {stale && <strong className="text-amber-700"> Your tasks changed since then. Refresh to plan again.</strong>}
          </p>
          {plan.warnings.length > 0 && (
            <ul role="status" className="grid gap-1 text-sm text-amber-800" aria-label="Warnings">
              {plan.warnings.map(w => <li key={w} className="flex gap-2"><AlertTriangle size={15} className="shrink-0 mt-0.5" />
                <span>{w} {/Reconnect|Calendar/.test(w) && <Button variant="text" onClick={onSettings}>Open Settings</Button>}</span></li>)}
            </ul>
          )}
          <p className="text-[0.95rem] leading-relaxed">{plan.narrative}</p>
          <p className={plan.workload.shortfall_minutes > 0 ? "shortfall text-sm" : "text-sm"}>{workloadLine(plan.workload)}</p>
          {plan.conflicts.length > 0 && (
            <ul className="grid gap-1 text-sm" aria-label="Overlaps">
              {plan.conflicts.map(c => (
                <li key={c.task_id + c.other_title + c.start_iso} className="shortfall">
                  “{c.task_title}” overlaps “{c.other_title}” by {minutesLabel(c.overlap_minutes)} ({clock(c.start_iso)}–{clock(c.end_iso)}).
                </li>
              ))}
            </ul>
          )}
          {plan.entries.length === 0 && plan.unplaced.length === 0
            ? <p className="text-sm text-muted">Nothing to plan today.</p>
            : <ul className="grid gap-3" aria-label="Plan">
              {plan.entries.map((entry, index) => (
                <li key={index} className="plan-line">
                  <span className="text-muted">{clock(entry.start_iso)}–{clock(entry.end_iso)}</span>
                  <span className="min-w-0">
                    <span className={entry.kind === "event" ? "" : "font-medium"}>{entry.title}</span>
                    <span className="text-xs text-muted ml-2">
                      {entry.kind === "event" ? "Meeting" : entry.kind === "task_block" ? "Time you set" : "Suggested time"}{entry.reason && entry.kind === "suggested" ? " · " + entry.reason : ""}
                    </span>
                    <span className="block">{link(entry.source)}</span>
                  </span>
                </li>
              ))}
            </ul>}
          {plan.unplaced.length > 0 && (
            <div>
              <h3 className="text-sm font-semibold flex items-center gap-2"><ListChecks size={15} /> Does not fit today</h3>
              <ul className="grid gap-2 mt-2 text-sm" aria-label="Does not fit today">
                {plan.unplaced.map((u, index) => (
                  <li key={index}><span className="font-medium">{u.title}</span> <span className="text-muted">· {minutesLabel(u.minutes)}. {u.reason}</span>
                    <span className="block">{link(u.source)}</span></li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
