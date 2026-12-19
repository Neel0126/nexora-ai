import { useState } from "react";
import { ChevronDown, ExternalLink, LoaderCircle, Pencil, Trash2 } from "lucide-react";
import { Deadline } from "./SuggestionList";
import { apiClient } from "../services/api";
import { editProblem, type Edit } from "../services/review";
import type { TaskItem } from "../types";

interface TaskRowProps {
  task: TaskItem;
  busy: boolean;
  onToggle: (task: TaskItem) => void;
  onSaved: (task: TaskItem) => void;
  onDeleted: (id: string) => void;
  /** Opens the email this task came from. Only offered for tasks that came from an inbox message. */
  onOpenMessage?: (messageId: string) => void;
}

export function TaskRow({ task, busy, onToggle, onSaved, onDeleted, onOpenMessage }: TaskRowProps) {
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
        <button className="icon-button" aria-label={"Edit " + task.title} disabled={disabled} onClick={startEdit}><Pencil size={16} /></button>
        <button className="icon-button" aria-label={"Delete " + task.title} disabled={disabled} onClick={() => { setError(null); setMode("delete"); }}><Trash2 size={16} /></button>
        {task.source_sentence && (
          <button className="icon-button" aria-expanded={source} aria-label={"Source for " + task.title} onClick={() => setSource(!source)}>
            <ChevronDown size={18} className={source ? "rotate-180" : ""} />
          </button>
        )}
      </div>
      {source && task.source_sentence && (
        <div className="ml-8 mt-3 text-sm text-muted">
          <blockquote>“{task.source_sentence}”</blockquote>
          {task.source_type === "email" && task.source_message_id && onOpenMessage && (
            <button className="link mt-2 flex items-center gap-1" onClick={() => onOpenMessage(task.source_message_id!)}>
              <ExternalLink size={13} /> Open the message
            </button>
          )}
        </div>
      )}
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
          <div className="flex gap-4">
            <button className="link flex items-center gap-1" disabled={!!problem || working} onClick={() => void save()}>
              {working && <LoaderCircle className="animate-spin" size={13} />} Save
            </button>
            <button className="link" disabled={working} onClick={() => setMode("view")}>Cancel</button>
          </div>
        </div>
      )}
      {mode === "delete" && (
        <div className="ml-8 mt-3 flex flex-wrap items-center gap-4 text-sm" role="alertdialog" aria-label={"Delete " + task.title}>
          <span>Delete this task? This cannot be undone.</span>
          <button className="link text-red-700 flex items-center gap-1" disabled={working} onClick={() => void remove()}>
            {working && <LoaderCircle className="animate-spin" size={13} />} Delete
          </button>
          <button className="link" disabled={working} onClick={() => setMode("view")}>Keep it</button>
        </div>
      )}
      {error && <p role="alert" className="ml-8 mt-2 text-xs text-red-700">{error}</p>}
    </li>
  );
}
