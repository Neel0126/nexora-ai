import { Button } from "../components/ui";
import { useCallback, useEffect, useState } from "react";
import { CalendarCheck, CalendarClock, Clock, Newspaper, Sun } from "lucide-react";
import { TaskRow } from "../components/TaskRow";
import { apiClient } from "../services/api";
import { blockLabel } from "../services/scheduling";
import { calendarNotice, eventTimeLabel, groupTasks, localDateString, slotLabel, summaryLines } from "../services/schedule";
import { useAppStore } from "../store/appStore";
import type { CalendarWriteStatus, DailyBriefing, TaskItem } from "../types";

export function TodayPage({ onOpenMessage, onSettings }: { onOpenMessage: (id: string) => void; onSettings: () => void }) {
  const { putTask, removeTask } = useAppStore();
  const [briefing, setBriefing] = useState<DailyBriefing | null>(null);
  const [error, setError] = useState(false);
  const [updating, setUpdating] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [writeStatus, setWriteStatus] = useState<CalendarWriteStatus | null>(null);
  const date = localDateString();

  const load = useCallback(async (signal?: AbortSignal) => {
    setError(false);
    try {
      const data = await apiClient.getTodayBriefing(date, signal);
      if (!signal?.aborted) setBriefing(data);
    } catch {
      if (!signal?.aborted) setError(true);
    }
  }, [date]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load, attempt]);

  useEffect(() => {
    const controller = new AbortController();
    apiClient.getCalendarWriteStatus(controller.signal).then(setWriteStatus).catch(() => {});
    return () => controller.abort();
  }, []);

  async function toggle(task: TaskItem) {
    setUpdating(task.id);
    try {
      putTask(await apiClient.toggleTask(task.id, !task.completed));
      await load();
    } catch {
      setError(true);
    } finally {
      setUpdating(null);
    }
  }

  const groups = briefing ? groupTasks(briefing) : null;
  const notice = calendarNotice(briefing?.calendar_status);
  const shown = new Set(groups ? [...groups.overdue, ...groups.dueToday, ...groups.needsDate].map(t => t.id) : []);
  const others = briefing ? briefing.tasks.filter(t => !t.completed && !shown.has(t.id)) : [];
  const row = (task: TaskItem) => (
    <TaskRow key={task.id} task={task} busy={!!updating} onToggle={t => void toggle(t)}
      onSaved={saved => { putTask(saved); void load(); }}
      onDeleted={id => { removeTask(id); void load(); }} onOpenMessage={onOpenMessage}
      scheduling={{ calendar: writeStatus, slots: briefing?.free_slots ?? [], onOpenSettings: onSettings }} />
  );
  const section = (title: string, items: TaskItem[], empty: string) => (
    <section className="panel" aria-label={title}>
      <h2 className="heading">{title} <span className="count">{items.length}</span></h2>
      {items.length ? <ul className="grid gap-3 mt-3">{items.map(row)}</ul> : <p className="text-sm text-muted mt-2">{empty}</p>}
    </section>
  );

  return (
    <>
      <div className="intro">
        <div>
          <h1>Daily briefing</h1>
          <p>{new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" })}.</p>
        </div>
      </div>
      {error && <p role="alert" className="text-red-700 mb-3">Couldn’t load today’s view. <Button variant="text" onClick={() => setAttempt(a => a + 1)}>Retry</Button></p>}
      {!briefing && !error && <p role="status" className="text-muted">Loading today…</p>}
      {briefing && groups && (
        <div className="grid gap-6">
          {notice && (
            <p role="status" className="text-sm text-muted">
              {notice.text} {notice.action && <Button variant="text" onClick={onSettings}>{notice.action === "reconnect" ? "Reconnect in Settings" : "Open Settings"}</Button>}
            </p>
          )}
          <section className="panel" aria-label="Daily briefing">
            <h2 className="heading"><span className="tile"><Newspaper /></span>At a glance</h2>
            <ul className="grid gap-1.5 mt-3 text-sm">
              {summaryLines(briefing).map((line, index) => <li key={index}>{line}</li>)}
            </ul>
            <p className="text-xs text-muted mt-3">Written by simple rules from your tasks and calendar. No AI is used and nothing leaves this app.</p>
          </section>
          {(briefing.calendar_status === "connected" || briefing.calendar_status === "sample") && (
            <div className="grid gap-6 md:grid-cols-2">
              <section className="panel" aria-label="Schedule">
                <h2 className="heading"><span className="tile"><CalendarClock /></span>Schedule <span className="count">{briefing.events.length}</span></h2>
                {briefing.events.length === 0 && <p className="text-sm text-muted mt-2">No events today.</p>}
                <ul className="grid gap-2 mt-3">
                  {briefing.events.map(event => (
                    <li key={event.id} className="flex gap-3 text-sm">
                      <span className="text-muted w-28 shrink-0">{eventTimeLabel(event)}</span>
                      <span>{event.title}</span>
                    </li>
                  ))}
                </ul>
              </section>
              <section className="panel" aria-label="Free time">
                <h2 className="heading"><span className="tile"><Clock /></span>Free time <span className="count">{briefing.free_slots?.length ?? 0}</span></h2>
                <p className="text-xs text-muted mt-1">Between 09:00 and 18:00, gaps of 30 minutes or more.</p>
                {!briefing.free_slots?.length && <p className="text-sm text-muted mt-2">No free gaps left today.</p>}
                <ul className="grid gap-2 mt-3 text-sm">
                  {briefing.free_slots?.map(slot => <li key={slot.start_iso}>{slotLabel(slot)}</li>)}
                </ul>
              </section>
            </div>
          )}
          {!!briefing.scheduled?.length && (
            <section className="panel" aria-label="Planned today">
              <h2 className="heading"><span className="tile"><CalendarCheck /></span>Planned today <span className="count">{briefing.scheduled.length}</span></h2>
              <ul className="grid gap-2 mt-3">
                {briefing.scheduled.map(task => (
                  <li key={task.id} className="flex gap-3 text-sm">
                    <span className="text-muted w-28 shrink-0">{blockLabel(task.scheduled_start ?? "", task.scheduled_end ?? "").replace(/^Today, /, "")}</span>
                    <span>{task.title}{task.calendar_event_id && <span className="text-sage"> · on calendar</span>}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {section("Overdue", groups.overdue, "Nothing is overdue.")}
          {section("Due today", groups.dueToday, "Nothing is due today.")}
          {section("Needs a date", groups.needsDate, "Every open task has a date or a deadline.")}
          {others.length > 0 && section("Other open tasks", others, "")}
          {briefing.tasks.length === 0 && (
            <div className="empty"><Sun /><h3>No tasks yet</h3><p className="text-sm text-muted">Review an email to add tasks.</p></div>
          )}
        </div>
      )}
    </>
  );
}
