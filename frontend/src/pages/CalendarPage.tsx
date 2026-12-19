import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { Button, IconButton } from "../components/ui";
import { TaskRow } from "../components/TaskRow";
import { apiClient } from "../services/api";
import { dayKey, monthGrid, monthTitle, shiftMonth, tasksByDay, undated } from "../services/month";
import { useAppStore } from "../store/appStore";
import type { CalendarWriteStatus, TaskItem } from "../types";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const SHOWN_PER_DAY = 3;

/** Every task of the month on a calendar. Pick one to open it, edit it, set its time or add it to Google Calendar. */
export function CalendarPage({ onOpenMessage, onSettings }: { onOpenMessage: (id: string) => void; onSettings: () => void }) {
  const { tasks, putTask, removeTask, refresh } = useAppStore();
  const today = new Date();
  const [{ year, month }, setView] = useState({ year: today.getFullYear(), month: today.getMonth() });
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [day, setDay] = useState<string | null>(null);
  const [writeStatus, setWriteStatus] = useState<CalendarWriteStatus | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [busy, setBusy] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(false);
    refresh(controller.signal).catch(() => { if (!controller.signal.aborted) setLoadError(true); });
    apiClient.getCalendarWriteStatus(controller.signal).then(setWriteStatus).catch(() => {});
    return () => controller.abort();
  }, [refresh]);

  const cells = useMemo(() => monthGrid(year, month), [year, month]);
  const byDay = useMemo(() => tasksByDay(tasks), [tasks]);
  const noDay = useMemo(() => undated(tasks), [tasks]);
  const selected = tasks.find(t => t.id === selectedId) ?? null;
  const todayKey = dayKey(today);
  const open = !!selected || !!day;

  // The native dialog gives focus handling, Escape to close and a backdrop. It follows the selection.
  useEffect(() => {
    const el = dialog.current;
    if (!el) return;
    if (open && !el.open) el.showModal();
    if (!open && el.open) el.close();
  }, [open]);

  function close() { setSelectedId(null); setDay(null); }
  const inMonth = cells.filter(c => c.inMonth).reduce((sum, c) => sum + (byDay.get(c.date)?.length ?? 0), 0);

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

  return (
    <>
      <div className="intro"><div><h1>Calendar</h1><p>Your tasks by day. A task sits on its planned time, or else its due date.</p></div></div>
      {loadError && <p role="alert" className="text-red-700 mb-3">Could not load your tasks. <Button variant="text" onClick={() => setLoadError(false)}>Dismiss</Button></p>}
      <div className="month-layout">
        <section className="panel month-panel" aria-label={"Calendar for " + monthTitle(year, month)}>
          <div className="flex flex-wrap items-center gap-2 mb-3">
            <h2 className="heading mr-auto" aria-live="polite">{monthTitle(year, month)} <span className="count">{inMonth}</span></h2>
            <IconButton label="Previous month" onClick={() => setView(v => shiftMonth(v.year, v.month, -1))}><ChevronLeft size={18} /></IconButton>
            <Button variant="quiet" size="sm" onClick={() => setView({ year: today.getFullYear(), month: today.getMonth() })}>Today</Button>
            <IconButton label="Next month" onClick={() => setView(v => shiftMonth(v.year, v.month, 1))}><ChevronRight size={18} /></IconButton>
          </div>
          <div className="month-grid" role="grid" aria-label={monthTitle(year, month)}>
            {WEEKDAYS.map(name => <div key={name} className="month-head" role="columnheader">{name}</div>)}
            {cells.map(cell => {
              const list = byDay.get(cell.date) ?? [];
              const extra = list.length - SHOWN_PER_DAY;
              return (
                <div key={cell.date} role="gridcell" aria-label={cell.date + (list.length ? `, ${list.length} tasks` : "")}
                  className={"month-cell" + (cell.inMonth ? "" : " out") + (cell.date === todayKey ? " today" : "")}>
                  <span className="month-day">{cell.day}</span>
                  {list.slice(0, SHOWN_PER_DAY).map(chip)}
                  {extra > 0 && <button type="button" className="month-more" onClick={() => setDay(cell.date)}>+{extra} more</button>}
                </div>
              );
            })}
          </div>
          {inMonth === 0 && <p className="text-sm text-muted mt-3">No tasks on a date this month.</p>}
        </section>

      </div>
      {noDay.length > 0 && (
        <section className="panel mt-6" aria-label="Tasks without a date">
          <h2 className="heading">No date <span className="count">{noDay.length}</span></h2>
          <p className="text-xs text-muted mt-1">These have no due date or planned time yet. Open one to set it.</p>
          <div className="month-undated mt-3">{noDay.map(chip)}</div>
        </section>
      )}
      <dialog ref={dialog} className="month-dialog" aria-label={selected ? "Task: " + selected.title : "Tasks on " + (day ?? "")}
        onClose={close} onClick={event => { if (event.target === dialog.current) close(); }}>
        <div className="flex items-center gap-2 mb-3">
          <h2 className="heading mr-auto">
            {selected ? "Task" : day ? new Date(day + "T00:00").toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" }) : ""}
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
        {!selected && day && <div className="grid gap-1.5">{(byDay.get(day) ?? []).map(chip)}</div>}
      </dialog>
    </>
  );
}
