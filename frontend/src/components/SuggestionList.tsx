import { useEffect, useRef, useState } from "react";
import { CalendarDays, Check, ChevronDown, ListChecks, Pencil, Plus, Undo2, X } from "lucide-react";
import { Button, IconButton } from "./ui";
import { applyEdit, confirmationKey, editProblem, saveSelected, selection, type Edit } from "../services/review";
import { formatDueDate } from "../services/dates";
import { apiClient } from "../services/api";
import { useAppStore } from "../store/appStore";
import type { Suggestion, TaskItem } from "../types";

interface SuggestionListProps {
  suggestions: Suggestion[];
  onViewTasks: () => void;
  saving: boolean;
  reviewing: boolean;
  setSaving: (value: boolean) => void;
  /** Called with the source sentence to highlight in the email, or null for none. */
  onHighlight?: (sentence: string | null) => void;
}

export function Deadline({ text, date }: { text: string | null; date?: string | null }) {
  const phrase = text?.replace(/^(by|due) /i, "");
  const label = date ? formatDueDate(date) : phrase ? phrase[0].toUpperCase() + phrase.slice(1) : "No deadline";
  const tone = !date && !phrase ? "undated" : /^today$/i.test(phrase ?? "") ? "today" : "dated";
  return <span className={"deadline " + tone} title={date && text ? text : undefined}><CalendarDays size={13} />
    {label}
    {!date && phrase && <span className="ml-1 text-[11px] opacity-70">· date not set</span>}
  </span>;
}

function SuggestionRow({ item, checked, saved, savedTask, rejected, edit, disabled, onChange, onEdit, onReject, onUndo, onHover, onPin }: {
  item: Suggestion;
  checked: boolean;
  saved: boolean;
  savedTask: TaskItem | undefined;
  rejected: boolean;
  edit: Edit | undefined;
  disabled: boolean;
  onChange: () => void;
  onEdit: (edit: Edit) => void;
  onReject: () => void;
  onUndo: () => void;
  onHover: (inside: boolean) => void;
  onPin: (open: boolean) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [editing, setEditing] = useState(false);
  // Once added, show what was actually saved, including any edits.
  const shown = savedTask ? { ...item, title: savedTask.title, deadline_text: savedTask.deadline_text,
    due_date: savedTask.due_date ?? null } : applyEdit(item, edit);
  const draft = edit ?? { title: item.title, deadline: item.deadline_text ?? "", due: item.due_date ?? "" };
  const problem = editing ? editProblem(draft) : null;
  if (rejected) {
    return (
      <li className="suggestion">
        <div className="flex items-center gap-3">
          <X size={19} className="text-muted shrink-0" />
          <span className="task-title line-through text-muted grow">{item.title}</span>
          <span className="text-xs text-muted shrink-0">Rejected</span>
          <Button variant="ghost" size="sm" icon={<Undo2 />} onClick={onUndo} disabled={disabled}>Undo</Button>
        </div>
      </li>
    );
  }
  return (
    <li className="suggestion" onMouseEnter={() => onHover(true)} onMouseLeave={() => onHover(false)}
      onFocus={() => onHover(true)} onBlur={() => onHover(false)}>
      <div className="flex items-start gap-3">
        <label className="flex items-start gap-3 grow cursor-pointer">
          {saved ? <Check size={19} className="text-emerald-600 shrink-0" /> :
            <input type="checkbox" checked={checked} onChange={onChange} disabled={disabled} />}
          <span className="flex flex-col items-start gap-2">
            <span className="task-title">{shown.title}</span>
            <span className="flex items-center gap-2">
              <Deadline text={shown.deadline_text} date={shown.due_date} />
              {!shown.deadline_text && !shown.due_date && !saved && <span className="text-xs text-amber-700">No deadline found. Add one or save without.</span>}
              {edit && !saved && <span className="text-xs text-muted">Edited</span>}
              {saved && <span className="text-xs text-emerald-700">Added</span>}
            </span>
          </span>
        </label>
        {!saved && (
          <>
            <IconButton label={"Edit " + shown.title} aria-pressed={editing}
              disabled={disabled} onClick={() => setEditing(!editing)}><Pencil size={16} /></IconButton>
            <IconButton label={"Reject " + shown.title} danger
              disabled={disabled} onClick={onReject}><X size={18} /></IconButton>
          </>
        )}
        <IconButton label={"Source for " + shown.title} aria-expanded={expanded} onClick={() => { setExpanded(!expanded); onPin(!expanded); }}>
          <ChevronDown size={18} className={expanded ? "rotate-180" : ""} />
        </IconButton>
      </div>
      {editing && !saved && (
        <div className="ml-8 mt-3 flex flex-col gap-2">
          <label className="text-xs text-muted flex flex-col gap-1">Task title
            <input className="border border-line rounded px-2 py-1 text-sm text-ink" value={draft.title}
              disabled={disabled} onChange={event => onEdit({ ...draft, title: event.target.value })} />
          </label>
          <label className="text-xs text-muted flex flex-col gap-1">Due date (leave empty if unsure)
            <input type="date" className="border border-line rounded px-2 py-1 text-sm text-ink" value={draft.due ?? ""}
              disabled={disabled} onChange={event => onEdit({ ...draft, due: event.target.value })} />
          </label>
          <label className="text-xs text-muted flex flex-col gap-1">Deadline wording (leave empty for none)
            <input className="border border-line rounded px-2 py-1 text-sm text-ink" value={draft.deadline}
              disabled={disabled} onChange={event => onEdit({ ...draft, deadline: event.target.value })} />
          </label>
          {problem && <p role="alert" className="text-xs text-red-700">{problem}</p>}
          <Button variant="quiet" size="sm" className="self-start" onClick={() => setEditing(false)} disabled={!!problem}>Done</Button>
        </div>
      )}
      {expanded && <blockquote className="ml-8 mt-3 text-sm text-muted">“{item.source_sentence}”</blockquote>}
    </li>
  );
}

export function SuggestionList({ suggestions, onViewTasks, saving, reviewing, setSaving, onHighlight }: SuggestionListProps) {
  const { tasks, putTask } = useAppStore();
  const submitting = useRef(false);
  const [excluded, setExcluded] = useState<string[]>([]);
  const [rejected, setRejected] = useState<string[]>([]);
  const [edits, setEdits] = useState<Record<string, Edit>>({});
  const [error, setError] = useState<string | null>(null);
  const [hover, setHover] = useState<string | null>(null);
  const [pinned, setPinned] = useState<string | null>(null);
  useEffect(() => { onHighlight?.(hover ?? pinned); }, [hover, pinned]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => onHighlight?.(null), []);  // eslint-disable-line react-hooks/exhaustive-deps
  const { saved, available, selected } = selection(suggestions, tasks, [...excluded, ...rejected]);
  const savedTasks = new Map(tasks.map(task => [confirmationKey(task), task]));
  const open = available.filter(item => !rejected.includes(confirmationKey(item)));
  const all = selected.length === open.length;
  const added = suggestions.length - available.length;
  const invalid = selected.some(item => {
    const edit = edits[confirmationKey(item)];
    return !!edit && editProblem(edit) !== null;
  });

  async function confirm() {
    if (submitting.current || reviewing || !selected.length) return;
    submitting.current = true;
    setError(null);
    setSaving(true);
    let current: Suggestion | undefined;
    try {
      // Edits are kept in state, so a failed save leaves them in place and a retry sends the same data.
      await saveSelected(selected.map(item => applyEdit(item, edits[confirmationKey(item)])),
        item => { current = item; return apiClient.createTask(item); }, putTask);
    } catch {
      setError(current ? "Couldn’t save “" + current.title + "”. Your edits are kept. Try again." :
        "Couldn’t save the tasks. Try again.");
    } finally {
      submitting.current = false;
      setSaving(false);
    }
  }

  return (
    <>
      <div className="panel-heading">
        <h2 className="heading"><span className="tile"><ListChecks /></span>Suggested tasks
          <span className="count">{suggestions.length}</span>
        </h2>
        {open.length > 0 && <Button variant="ghost" size="sm" disabled={saving}
          onClick={() => setExcluded(all ? open.map(confirmationKey) : [])}>
          {all ? "Deselect all" : "Select all"}
        </Button>}
      </div>
      <ul className="suggestions" aria-label="Suggested tasks">
        {suggestions.map(item => {
          const key = confirmationKey(item);
          const checked = !excluded.includes(key);
          return <SuggestionRow key={key} item={item} saved={saved.has(key)} savedTask={savedTasks.get(key)} checked={checked}
            rejected={rejected.includes(key)} edit={edits[key]} disabled={saving}
            onChange={() => setExcluded(checked ? [...excluded, key] : excluded.filter(s => s !== key))}
            onEdit={edit => setEdits(current => ({ ...current, [key]: edit }))}
            onReject={() => setRejected(current => [...current, key])}
            onUndo={() => setRejected(current => current.filter(s => s !== key))}
            onHover={inside => setHover(inside ? item.source_sentence : null)}
            onPin={open => setPinned(open ? item.source_sentence : null)} />;
        })}
      </ul>
      {error && <p role="alert" className="text-sm text-red-700 mb-3">{error}</p>}
      {invalid && <p role="alert" className="text-sm text-red-700 mb-3">Fix the edited task before adding.</p>}
      {added > 0 && available.length > 0 && <Button variant="text" className="mb-3 self-start" onClick={onViewTasks} disabled={saving}>
        {added} added. View my tasks
      </Button>}
      {available.length > 0 ?
        <Button variant="primary" size="lg" block loading={saving} icon={<Plus />}
          disabled={reviewing || !selected.length || invalid} onClick={confirm}>
          {saving ? "Adding…" : "Add to my tasks (" + selected.length + ")"}
        </Button> :
        <Button variant="secondary" size="lg" block icon={<Check />} onClick={event => {
          // A fast response can change the action between the clicks of a double-click.
          if (event.detail < 2) onViewTasks();
        }}>Added. View my tasks</Button>}
    </>
  );
}
