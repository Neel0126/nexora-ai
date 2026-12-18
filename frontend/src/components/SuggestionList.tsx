import { useRef, useState } from "react";
import { CalendarDays, Check, ChevronDown, ListChecks, LoaderCircle, Plus } from "lucide-react";
import { confirmationKey, saveSelected, selection } from "../services/review";
import { apiClient } from "../services/api";
import { useAppStore } from "../store/appStore";
import type { Suggestion } from "../types";

interface SuggestionListProps {
  suggestions: Suggestion[];
  onViewTasks: () => void;
  saving: boolean;
  reviewing: boolean;
  setSaving: (value: boolean) => void;
}

export function Deadline({ text }: { text: string | null }) {
  const date = text?.replace(/^(by|due) /i, "");
  const tone = !date ? "undated" : /^today$/i.test(date) ? "today" : "dated";
  return <span className={"deadline " + tone}><CalendarDays size={13} />
    {date ? date[0].toUpperCase() + date.slice(1) : "No deadline"}
  </span>;
}

function SuggestionRow({ item, checked, saved, disabled, onChange }: {
  item: Suggestion;
  checked: boolean;
  saved: boolean;
  disabled: boolean;
  onChange: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  return (
    <li className="suggestion">
      <div className="flex items-start gap-3">
        <label className="flex items-start gap-3 grow cursor-pointer">
          {saved ? <Check size={19} className="text-emerald-600 shrink-0" /> :
            <input type="checkbox" checked={checked} onChange={onChange} disabled={disabled} />}
          <span className="flex flex-col items-start gap-2">
            <span className="task-title">{item.title}</span>
            <span className="flex items-center gap-2">
              <Deadline text={item.deadline_text} />
              {saved && <span className="text-xs text-emerald-700">Added</span>}
            </span>
          </span>
        </label>
        <button className="icon-button" aria-expanded={expanded} aria-label={"Source for " + item.title}
          onClick={() => setExpanded(!expanded)}>
          <ChevronDown size={18} className={expanded ? "rotate-180" : ""} />
        </button>
      </div>
      {expanded && <blockquote className="ml-8 mt-3 text-sm text-muted">“{item.source_sentence}”</blockquote>}
    </li>
  );
}

export function SuggestionList({ suggestions, onViewTasks, saving, reviewing, setSaving }: SuggestionListProps) {
  const { tasks, putTask } = useAppStore();
  const submitting = useRef(false);
  const [excluded, setExcluded] = useState<string[]>([]);
  const [error, setError] = useState(false);
  const { saved, available, selected } = selection(suggestions, tasks, excluded);
  const all = selected.length === available.length;
  const added = suggestions.length - available.length;

  async function confirm() {
    if (submitting.current || reviewing || !selected.length) return;
    submitting.current = true;
    setError(false);
    setSaving(true);
    try {
      await saveSelected(selected, apiClient.createTask, putTask);
    } catch {
      setError(true);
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
        {available.length > 0 && <button className="link" disabled={saving}
          onClick={() => setExcluded(all ? available.map(confirmationKey) : [])}>
          {all ? "Deselect all" : "Select all"}
        </button>}
      </div>
      <ul className="suggestions" aria-label="Suggested tasks">
        {suggestions.map(item => {
          const key = confirmationKey(item);
          const checked = !excluded.includes(key);
          return <SuggestionRow key={key} item={item} saved={saved.has(key)} checked={checked}
            disabled={saving} onChange={() => setExcluded(checked ? [...excluded, key] : excluded.filter(s => s !== key))} />;
        })}
      </ul>
      {error && <p role="alert" className="text-sm text-red-700 mb-3">Couldn’t save all tasks. Check the API and try again.</p>}
      {added > 0 && available.length > 0 && <button className="link mb-3 self-start" onClick={onViewTasks} disabled={saving}>
        {added} added · View my tasks →
      </button>}
      {available.length > 0 ?
        <button className="primary secondary" disabled={saving || reviewing || !selected.length} onClick={confirm}>
          {saving ? <LoaderCircle className="animate-spin" /> : <Plus />}
          {saving ? "Adding…" : "Add to my tasks (" + selected.length + ")"}
        </button> :
        <button className="primary secondary" onClick={event => {
          // A fast response can change the action between the clicks of a double-click.
          if (event.detail < 2) onViewTasks();
        }}><Check /> Added · View my tasks</button>}
    </>
  );
}
