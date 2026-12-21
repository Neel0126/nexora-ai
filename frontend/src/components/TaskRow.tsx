import { useState } from "react";
import { ChevronDown, ExternalLink, Pencil, Trash2 } from "lucide-react";
import { Button, IconButton } from "./ui";
import { Deadline } from "./SuggestionList";
import { TaskSchedule } from "./TaskSchedule";
import { LabelBadges } from "./LabelBadges";
import { StepsPanel } from "./StepsPanel";
import { apiClient } from "../services/api";
import { editProblem, type Edit } from "../services/review";
import type { CalendarWriteStatus, Category, FreeSlot, TaskItem, Urgency } from "../types";

interface TaskRowProps {
  task: TaskItem;
  busy: boolean;
  onToggle: (task: TaskItem) => void;
  onSaved: (task: TaskItem) => void;
  onDeleted: (id: string) => void;
  /** Opens the email this task came from. Only offered for tasks that came from an inbox message. */
  onOpenMessage?: (messageId: string) => void;
  /** When given, the row can set a time block and put it on Google Calendar. */
  scheduling?: { calendar: CalendarWriteStatus | null; slots: FreeSlot[]; onOpenSettings?: () => void };
}

export function TaskRow({ task, busy, onToggle, onSaved, onDeleted, onOpenMessage, scheduling }: TaskRowProps) {
  const [mode, setMode] = useState<"view" | "edit" | "delete">("view");
  const [source, setSource] = useState(false);
  const [draft, setDraft] = useState<Edit>({ title: task.title, deadline: task.deadline_text ?? "", due: task.due_date ?? "" });
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const problem = mode === "edit" ? editProblem(draft) : null;
  const disabled = busy || working;

  function startEdit() {
    setDraft({ title: task.title, deadline: task.deadline_text ?? "", due: task.due_date ?? "" });
    setError(null);
    setMode("edit");
  }

  async function save() {
    if (problem || working) return;
    setWorking(true);
    setError(null);
    try {
      // Only fields that changed are sent. An emptied deadline or date is sent as null to clear it.
      const changes: Parameters<typeof apiClient.updateTask>[1] = {};
      if (draft.title.trim() !== task.title) changes.title = draft.title.trim();
      if ((draft.deadline.trim() || null) !== task.deadline_text) changes.deadline_text = draft.deadline.trim() || null;
      if ((draft.due || null) !== (task.due_date ?? null)) changes.due_date = draft.due || null;
      if (Object.keys(changes).length) onSaved(await apiClient.updateTask(task.id, changes));
      setMode("view");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save. Your changes are kept. Try again.");
    } finally {
      setWorking(false);
    }
  }

  async function saveLabels(change: { category?: Category; urgency?: Urgency }) {
    if (working) return;
    setWorking(true);
    setError(null);
    try {
      onSaved(await apiClient.updateTask(task.id, change));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the label. Try again.");
    } finally {
      setWorking(false);
    }
  }

  async function remove() {
    if (working) return;
    setWorking(true);
    setError(null);
    try {
      await apiClient.deleteTask(task.id);
      onDeleted(task.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete. Try again.");
      setWorking(false);
    }
  }

  return (
    <li className="suggestion">
      <div className="flex items-start justify-between gap-3">
        <label className="flex items-start gap-3 cursor-pointer grow">
          <input type="checkbox" checked={task.completed} disabled={disabled} onChange={() => onToggle(task)} />
          <span className="flex flex-col items-start gap-2">
            <span className={task.completed ? "line-through text-muted" : "task-title"}>{task.title}</span>
            <Deadline text={task.deadline_text} date={task.due_date} />
          </span>
        </label>
        <IconButton label={"Edit " + task.title} disabled={disabled} onClick={startEdit}><Pencil size={16} /></IconButton>
        <IconButton label={"Delete " + task.title} danger disabled={disabled} onClick={() => { setError(null); setMode("delete"); }}><Trash2 size={16} /></IconButton>
        {task.source_sentence && (
          <IconButton label={"Source for " + task.title} aria-expanded={source} onClick={() => setSource(!source)}>
            <ChevronDown size={18} className={source ? "rotate-180" : ""} />
          </IconButton>
        )}
      </div>
      <div className="ml-8 mt-2">
        <LabelBadges title={task.title} category={task.category} urgency={task.urgency} disabled={disabled}
          onChange={change => void saveLabels(change)} />
      </div>
      {source && task.source_sentence && (
        <div className="ml-8 mt-3 text-sm text-muted">
          <blockquote>“{task.source_sentence}”</blockquote>
          {task.source_type === "email" && task.source_message_id && onOpenMessage && (
            <Button variant="text" className="mt-2" icon={<ExternalLink />} onClick={() => onOpenMessage(task.source_message_id!)}>
              Open the message
            </Button>
          )}
        </div>
      )}
      {scheduling && !task.completed && mode === "view" && (
        <TaskSchedule task={task} slots={scheduling.slots} calendar={scheduling.calendar} disabled={busy || working}
          onChanged={onSaved} onOpenSettings={scheduling.onOpenSettings} />
      )}
      {!task.completed && mode === "view" && <StepsPanel task={task} disabled={busy || working} onSaved={onSaved} />}
      {mode === "edit" && (
        <div className="ml-8 mt-3 flex flex-col gap-2">
          <label className="text-xs text-muted flex flex-col gap-1">Task title
            <input className="border border-line rounded px-2 py-1 text-sm text-ink" value={draft.title} disabled={working}
              onChange={event => setDraft({ ...draft, title: event.target.value })} />
          </label>
          <label className="text-xs text-muted flex flex-col gap-1">Due date (leave empty if unsure)
            <input type="date" className="border border-line rounded px-2 py-1 text-sm text-ink" value={draft.due ?? ""} disabled={working}
              onChange={event => setDraft({ ...draft, due: event.target.value })} />
          </label>
          <label className="text-xs text-muted flex flex-col gap-1">Deadline wording (leave empty for none)
            <input className="border border-line rounded px-2 py-1 text-sm text-ink" value={draft.deadline} disabled={working}
              onChange={event => setDraft({ ...draft, deadline: event.target.value })} />
          </label>
          {problem && <p role="alert" className="text-xs text-red-700">{problem}</p>}
          <div className="flex gap-2">
            <Button variant="primary" size="sm" loading={working} disabled={!!problem} onClick={() => void save()}>Save</Button>
            <Button variant="ghost" size="sm" disabled={working} onClick={() => setMode("view")}>Cancel</Button>
          </div>
        </div>
      )}
      {mode === "delete" && (
        <div className="ml-8 mt-3 flex flex-wrap items-center gap-4 text-sm" role="alertdialog" aria-label={"Delete " + task.title}>
          <span>{task.calendar_event_id ? "Delete this task and its Google Calendar event? This cannot be undone." : "Delete this task? This cannot be undone."}</span>
          <Button variant="danger" solid size="sm" loading={working} onClick={() => void remove()}>Delete</Button>
          <Button variant="ghost" size="sm" disabled={working} onClick={() => setMode("view")}>Keep it</Button>
        </div>
      )}
      {error && <p role="alert" className="ml-8 mt-2 text-xs text-red-700">{error}</p>}
    </li>
  );
}
