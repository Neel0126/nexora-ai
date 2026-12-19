import { useState } from "react";
import { CalendarCheck, CalendarPlus, Clock, Trash2 } from "lucide-react";
import { Button } from "./ui";
import { apiClient } from "../services/api";
import { blockFromSlot, blockLabel, inputsFromIso, isScheduled, offsetIso, scheduleProblem } from "../services/scheduling";
import { slotLabel } from "../services/schedule";
import type { CalendarWriteStatus, FreeSlot, TaskItem } from "../types";

interface Props {
  task: TaskItem;
  /** Free gaps today, offered as quick picks. */
  slots?: FreeSlot[];
  /** null while unknown or when the server cannot add events at all. */
  calendar: CalendarWriteStatus | null;
  disabled?: boolean;
  onChanged: (task: TaskItem) => void;
  onOpenSettings?: () => void;
}

/** A task's time block, and the explicit button that puts it on Google Calendar. Nothing here runs by itself. */
export function TaskSchedule({ task, slots = [], calendar, disabled, onChanged, onOpenSettings }: Props) {
  const current = inputsFromIso(task.scheduled_start);
  const endNow = inputsFromIso(task.scheduled_end);
  const [editing, setEditing] = useState(false);
  const [date, setDate] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [working, setWorking] = useState<null | "save" | "clear" | "add" | "remove">(null);
  const [error, setError] = useState<string | null>(null);
  const scheduled = isScheduled(task);
  const onCalendar = !!task.calendar_event_id;
  const canAdd = !!calendar?.available;
  const problem = editing ? scheduleProblem(date, start, end) : null;
  const busy = disabled || working !== null;
  const sample = !!calendar?.sample;

  function open() {
    const fallback = slots[0] ? blockFromSlot(slots[0]) : null;
    setDate(current?.date ?? fallback?.date ?? new Date().toLocaleDateString("sv-SE"));
    setStart(current?.time ?? fallback?.start ?? "10:00");
    setEnd(endNow?.time ?? fallback?.end ?? "11:00");
    setError(null);
    setEditing(true);
  }

  async function run<T>(kind: NonNullable<typeof working>, job: () => Promise<T>, then: (value: T) => void) {
    setWorking(kind);
    setError(null);
    try {
      then(await job());
    } catch (err) {
      setError(err instanceof Error ? err.message : "That did not work. Try again.");
    } finally {
      setWorking(null);
    }
  }

  async function save() {
    const from = offsetIso(date, start), to = offsetIso(date, end);
    if (problem || !from || !to) return;
    setWorking("save");
    setError(null);
    try {
      let saved = await apiClient.setTaskSchedule(task.id, from, to);
      onChanged(saved);
      setEditing(false);
      // An event that is already on Google Calendar follows the new time, so the two never disagree.
      if (saved.calendar_event_id) {
        try {
          saved = await apiClient.addTaskToCalendar(task.id);
          onChanged(saved);
        } catch (err) {
          setError((err instanceof Error ? err.message : "Google Calendar was not updated.") + " The time is saved here. Press Update on Google Calendar to retry.");
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the time. Try again.");
    } finally {
      setWorking(null);
    }
  }

  return (
    <div className="ml-8 mt-3 text-sm" data-testid="task-schedule">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        {scheduled && (
          <span className="inline-flex items-center gap-1.5 font-medium">
            <Clock size={15} aria-hidden="true" />{blockLabel(task.scheduled_start!, task.scheduled_end!)}
          </span>
        )}
        {onCalendar && (
          <span className="inline-flex items-center gap-1.5 text-sage">
            <CalendarCheck size={15} aria-hidden="true" />{sample ? "On the sample calendar" : "On Google Calendar"}
          </span>
        )}
        {!editing && (
          <Button variant="text" size="sm" disabled={busy} onClick={open}>{scheduled ? "Change time" : "Set a time"}</Button>
        )}
        {scheduled && !onCalendar && !editing && (
          <Button variant="text" size="sm" disabled={busy} loading={working === "clear"} icon={<Trash2 />}
            onClick={() => void run("clear", () => apiClient.clearTaskSchedule(task.id), onChanged)}>Remove time</Button>
        )}
        {scheduled && !editing && canAdd && calendar?.connected && (
          <Button variant="quiet" size="sm" disabled={busy} loading={working === "add"} icon={<CalendarPlus />}
            onClick={() => void run("add", () => apiClient.addTaskToCalendar(task.id), onChanged)}>
            {onCalendar ? "Update " + (sample ? "sample calendar" : "Google Calendar") : sample ? "Add to sample calendar" : "Add to Google Calendar"}
          </Button>
        )}
        {scheduled && !editing && canAdd && !calendar?.connected && onOpenSettings && (
          <Button variant="text" size="sm" onClick={onOpenSettings}>Allow adding to Google Calendar…</Button>
        )}
        {onCalendar && !editing && (
          <Button variant="text" size="sm" disabled={busy} loading={working === "remove"}
            onClick={() => void run("remove", () => apiClient.removeTaskFromCalendar(task.id), onChanged)}>
            {sample ? "Remove from sample calendar" : "Remove from Google Calendar"}
          </Button>
        )}
      </div>
      {editing && (
        <div className="mt-3 flex flex-col gap-3">
          {slots.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-muted">Free today:</span>
              {slots.slice(0, 4).map(slot => (
                <button key={slot.start_iso} type="button" className="chip" disabled={busy}
                  onClick={() => { const block = blockFromSlot(slot); if (block) { setDate(block.date); setStart(block.start); setEnd(block.end); } }}>
                  {slotLabel(slot)}
                </button>
              ))}
            </div>
          )}
          <div className="flex flex-wrap items-end gap-3">
            <label className="text-xs text-muted flex flex-col gap-1">Day
              <input type="date" className="border border-line rounded px-2 py-1 text-sm text-ink" value={date} disabled={busy} onChange={e => setDate(e.target.value)} />
            </label>
            <label className="text-xs text-muted flex flex-col gap-1">From
              <input type="time" className="border border-line rounded px-2 py-1 text-sm text-ink" value={start} disabled={busy} onChange={e => setStart(e.target.value)} />
            </label>
            <label className="text-xs text-muted flex flex-col gap-1">To
              <input type="time" className="border border-line rounded px-2 py-1 text-sm text-ink" value={end} disabled={busy} onChange={e => setEnd(e.target.value)} />
            </label>
          </div>
          {problem && <p role="alert" className="text-xs text-red-700">{problem}</p>}
          {onCalendar && <p className="text-xs text-muted">The event on Google Calendar moves to the new time when you save.</p>}
          <div className="flex gap-2">
            <Button variant="primary" size="sm" loading={working === "save"} disabled={!!problem} onClick={() => void save()}>Save time</Button>
            <Button variant="ghost" size="sm" disabled={busy} onClick={() => setEditing(false)}>Cancel</Button>
          </div>
        </div>
      )}
      {error && <p role="alert" className="mt-2 text-xs text-red-700">{error}</p>}
    </div>
  );
}
