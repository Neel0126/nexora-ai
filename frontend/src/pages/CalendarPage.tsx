import { useEffect, useMemo, useRef, useState } from "react";
import { CalendarDays, ChevronLeft, ChevronRight, ListChecks, Mail, X } from "lucide-react";
import { Button, IconButton } from "../components/ui";
import { TaskRow } from "../components/TaskRow";
import { apiClient, type RangeStatus } from "../services/api";
import { dayKey, eventsByDay, gridRange, monthCounts, monthGrid, monthTitle, shiftMonth, tasksByDay, undated } from "../services/month";
import { eventTimeLabel } from "../services/schedule";
import { sortTasks } from "../services/taskOrder";
import { hashForView, viewFromHash, type TaskView } from "../routes";
import { useAppStore } from "../store/appStore";
import type { CalendarEventSummary, CalendarWriteStatus, TaskItem } from "../types";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const SHOWN_PER_DAY = 3;
const SHOW_EVENTS_KEY = "nexora.month.showEvents";

const RANGE_NOTES: Record<Exclude<RangeStatus, "ok">, string> = {
  not_connected: "Google Calendar is not connected, so only your tasks are shown.",
  reconnect_required: "Google Calendar access expired, so only your tasks are shown.",
  unavailable: "Google Calendar could not be reached, so only your tasks are shown.",
};

/** Every task of the month on a calendar. Pick one to open it, edit it, set its time or add it to Google Calendar. */
export function CalendarPage({ onOpenMessage, onSettings, onReview }: { onOpenMessage: (id: string) => void; onSettings: () => void; onReview: () => void }) {
  const { tasks, putTask, removeTask, refresh } = useAppStore();
  const today = new Date();
  const [{ year, month }, setView] = useState({ year: today.getFullYear(), month: today.getMonth() });
  // List or month. The address says which (#tasks or #calendar), so a refresh keeps the view.
  const [view, setViewState] = useState<TaskView>(() => viewFromHash(window.location.hash));
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [day, setDay] = useState<string | null>(null);
  const [writeStatus, setWriteStatus] = useState<CalendarWriteStatus | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [busy, setBusy] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const [showEvents, setShowEvents] = useState(() => { try { return localStorage.getItem(SHOW_EVENTS_KEY) !== "off"; } catch { return true; } });
  const [events, setEvents] = useState<CalendarEventSummary[]>([]);
  const [rangeStatus, setRangeStatus] = useState<RangeStatus | "loading">("loading");
  const [eventOpen, setEventOpen] = useState<CalendarEventSummary | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(false);
    refresh(controller.signal).catch(() => { if (!controller.signal.aborted) setLoadError(true); });
    apiClient.getCalendarWriteStatus(controller.signal).then(setWriteStatus).catch(() => {});
    return () => controller.abort();
  }, [refresh]);

  const cells = useMemo(() => monthGrid(year, month), [year, month]);

  // Read-only events for the days on screen. Nothing is stored. A failure leaves the tasks as they are.
  useEffect(() => {
    if (!showEvents || view !== "month") { setEvents([]); return; }
    const controller = new AbortController();
    const { first, last } = gridRange(cells);
    setRangeStatus("loading");
    apiClient.getCalendarRange(first, last, controller.signal)
      .then(result => { setEvents(result.events); setRangeStatus(result.status); })
      .catch(() => {});
    return () => controller.abort();
  }, [cells, showEvents, view]);

  function changeShowEvents(next: boolean) {
    setShowEvents(next);
    try { localStorage.setItem(SHOW_EVENTS_KEY, next ? "on" : "off"); } catch { /* the choice just is not remembered */ }
  }
  const eventDays = useMemo(() => eventsByDay(events), [events]);
  const byDay = useMemo(() => tasksByDay(tasks), [tasks]);
  const noDay = useMemo(() => undated(tasks), [tasks]);
  const selected = tasks.find(t => t.id === selectedId) ?? null;
  const todayKey = dayKey(today);
  const open = !!selected || !!day || !!eventOpen;

  // The native dialog gives focus handling, Escape to close and a backdrop. It follows the selection.
  useEffect(() => {
    const el = dialog.current;
    if (!el) return;
    if (open && !el.open) el.showModal();
    if (!open && el.open) el.close();
  }, [open]);

  function close() { setSelectedId(null); setDay(null); setEventOpen(null); }

  function changeView(next: TaskView) {
    close();
    setViewState(next);
    window.history.replaceState(null, "", window.location.pathname + window.location.search + hashForView(next));
  }
  useEffect(() => {
    const follow = () => setViewState(viewFromHash(window.location.hash));
    window.addEventListener("popstate", follow);
    return () => window.removeEventListener("popstate", follow);
  }, []);
  const counts = useMemo(() => monthCounts(cells, byDay, eventDays, showEvents), [cells, byDay, eventDays, showEvents]);

  async function toggle(task: TaskItem) {
    setBusy(true);
    try { putTask(await apiClient.toggleTask(task.id, !task.completed)); } catch { setLoadError(true); } finally { setBusy(false); }
  }

  const chip = (task: TaskItem) => (
    <button key={task.id} type="button" className={"month-task" + (task.completed ? " done" : "") + (task.id === selectedId ? " on" : "")}
      aria-pressed={task.id === selectedId} title={task.title} onClick={() => setSelectedId(task.id)}>
      {task.scheduled_start && <span className="month-time">{new Date(task.scheduled_start).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}</span>}
      <span className="month-title">{task.title}</span>
    </button>
  );

  const eventChip = (event: CalendarEventSummary, day: string) => (
    <button key={event.id + day} type="button" className="month-event" title={event.title} onClick={() => setEventOpen(event)}>
      {!event.is_all_day && <span className="month-time">{eventTimeLabel(event).slice(0, 5)}</span>}
      <span className="month-title">{event.title}</span>
    </button>
  );

  return (
    <>
      <h1 className="sr-only">Calendar</h1>
      <div className="view-bar">
        <div className="view-switch" role="group" aria-label="View">
          <button type="button" aria-pressed={view === "list"} onClick={() => changeView("list")}><ListChecks size={16} />List</button>
          <button type="button" aria-pressed={view === "month"} onClick={() => changeView("month")}><CalendarDays size={16} />Month</button>
        </div>
      </div>
      {loadError && <p role="alert" className="text-red-700 mb-3">Could not load your tasks. <Button variant="text" onClick={() => setLoadError(false)}>Dismiss</Button></p>}
      {view === "list" && (
        <section className="panel" aria-label="Task list">
          <div className="panel-heading">
            <h2 className="heading"><span className="tile"><ListChecks /></span>Tasks <span className="count">{tasks.length}</span></h2>
            <Button variant="quiet" size="sm" icon={<Mail />} onClick={onReview}>Review email</Button>
          </div>
          {!tasks.length && !loadError && (
            <div className="empty"><ListChecks /><h3>No tasks yet</h3>
              <Button variant="primary" size="sm" icon={<Mail />} onClick={onReview}>Review an email to add tasks</Button>
            </div>
          )}
          <ul className="grid gap-3">
            {sortTasks(tasks).map(task => (
              <TaskRow key={task.id} task={task} busy={busy} onToggle={t => void toggle(t)} onSaved={putTask} onDeleted={removeTask}
                onOpenMessage={onOpenMessage} scheduling={{ calendar: writeStatus, slots: [], onOpenSettings: onSettings }} />
            ))}
          </ul>
        </section>
      )}
      {view === "month" && <>
      <div className="month-layout">
        <section className="panel month-panel" aria-label={"Calendar for " + monthTitle(year, month)}>
          <div className="flex flex-wrap items-center gap-2 mb-3">
            <h2 className="heading mr-auto" aria-live="polite">{monthTitle(year, month)} <span className="count" aria-label={counts.total + " in this month"}>{counts.total}</span>
              {showEvents && counts.events > 0 && <span className="text-sm font-normal text-muted ml-2">{counts.tasks} {counts.tasks === 1 ? "task" : "tasks"} · {counts.events} Google {counts.events === 1 ? "event" : "events"}</span>}
            </h2>
            <IconButton label="Previous month" onClick={() => setView(v => shiftMonth(v.year, v.month, -1))}><ChevronLeft size={18} /></IconButton>
            <Button variant="quiet" size="sm" onClick={() => setView({ year: today.getFullYear(), month: today.getMonth() })}>Today</Button>
            <IconButton label="Next month" onClick={() => setView(v => shiftMonth(v.year, v.month, 1))}><ChevronRight size={18} /></IconButton>
          </div>
          <div className="month-grid" role="grid" aria-label={monthTitle(year, month)}>
            {WEEKDAYS.map(name => <div key={name} className="month-head" role="columnheader">{name}</div>)}
            {cells.map(cell => {
              const list = byDay.get(cell.date) ?? [];
              const dayEvents = showEvents ? eventDays.get(cell.date) ?? [] : [];
              const room = Math.max(0, SHOWN_PER_DAY - list.length);
              const extra = list.length + dayEvents.length - SHOWN_PER_DAY;
              return (
                <div key={cell.date} role="gridcell" aria-label={cell.date + (list.length ? `, ${list.length} tasks` : "") + (dayEvents.length ? `, ${dayEvents.length} Google events` : "")}
                  className={"month-cell" + (cell.inMonth ? "" : " out") + (cell.date === todayKey ? " today" : "")}>
                  <span className="month-day">{cell.day}</span>
                  {list.slice(0, SHOWN_PER_DAY).map(chip)}
                  {dayEvents.slice(0, room).map(event => eventChip(event, cell.date))}
                  {extra > 0 && <button type="button" className="month-more" onClick={() => setDay(cell.date)}>+{extra} more</button>}
                </div>
              );
            })}
          </div>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 mt-3 text-sm">
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={showEvents} onChange={event => changeShowEvents(event.target.checked)} />
              Show Google Calendar events
            </label>
            {showEvents && rangeStatus === "loading" && <span role="status" className="text-xs text-muted">Loading events…</span>}
            {showEvents && rangeStatus !== "ok" && rangeStatus !== "loading" && (
              <span role="status" className="text-xs text-muted">
                {RANGE_NOTES[rangeStatus]}{" "}
                {rangeStatus !== "unavailable" && <Button variant="text" size="sm" onClick={onSettings}>Open Settings</Button>}
              </span>
            )}
            {showEvents && rangeStatus === "ok" && <span className="text-xs text-muted"><span className="month-key" aria-hidden="true" />Grey items are read from Google Calendar. You cannot change them here.</span>}
          </div>
          {counts.total === 0 && <p className="text-sm text-muted mt-3">{showEvents ? "No tasks or Google events this month." : "No tasks on a date this month."}</p>}
        </section>

      </div>
      {noDay.length > 0 && (
        <section className="panel mt-6" aria-label="Tasks without a date">
          <h2 className="heading">No date <span className="count">{noDay.length}</span></h2>
          <p className="text-xs text-muted mt-1">These have no due date or planned time yet. Open one to set it.</p>
          <div className="month-undated mt-3">{noDay.map(chip)}</div>
        </section>
      )}
      </>}
      <dialog ref={dialog} className="month-dialog" aria-label={selected ? "Task: " + selected.title : eventOpen ? "Event: " + eventOpen.title : "Tasks on " + (day ?? "")}
        onClose={close} onClick={event => { if (event.target === dialog.current) close(); }}>
        <div className="flex items-center gap-2 mb-3">
          <h2 className="heading mr-auto">
            {selected ? "Task" : eventOpen ? "Google Calendar event" : day ? new Date(day + "T00:00").toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" }) : ""}
          </h2>
          <IconButton label="Close" onClick={close}><X size={16} /></IconButton>
        </div>
        {selected && (
          <ul>
            <TaskRow key={selected.id} task={selected} busy={busy} onToggle={t => void toggle(t)}
              onSaved={putTask} onDeleted={id => { removeTask(id); close(); }} onOpenMessage={onOpenMessage}
              scheduling={{ calendar: writeStatus, slots: [], onOpenSettings: onSettings }} />
          </ul>
        )}
        {!selected && eventOpen && (
          <div className="text-sm">
            <p className="font-medium text-base">{eventOpen.title}</p>
            <p className="mt-1 text-muted">{eventOpen.is_all_day ? "All day" : eventTimeLabel(eventOpen)}</p>
            <p className="mt-3 text-xs text-muted">Read from your Google Calendar. Nexora only shows it and cannot change it. Edit it in Google Calendar.</p>
          </div>
        )}
        {!selected && !eventOpen && day && (
          <div className="grid gap-1.5">
            {(byDay.get(day) ?? []).map(chip)}
            {(showEvents ? eventDays.get(day) ?? [] : []).map(event => eventChip(event, day))}
          </div>
        )}
      </dialog>
    </>
  );
}
