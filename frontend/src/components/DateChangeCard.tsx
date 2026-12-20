import { useState } from "react";
import { ArrowRightLeft, Check } from "lucide-react";
import { Button } from "./ui";
import { apiClient } from "../services/api";
import { currentDateLabel, proposedDateLabel } from "../services/insights";
import { useAppStore } from "../store/appStore";
import type { DateChange } from "../types";

/** A later email says a saved task's date has changed. Both sentences are shown side by side, and nothing changes
 *  until the person chooses. A question such as "Could we do Thursday?" never reaches this card. */
export function DateChangeCard({ change }: { change: DateChange }) {
  const { putTask } = useAppStore();
  const [state, setState] = useState<"open" | "saving" | "updated" | "kept">("open");
  const [error, setError] = useState<string | null>(null);

  async function accept() {
    setState("saving");
    setError(null);
    try {
      putTask(await apiClient.updateTask(change.task_id, {
        deadline_text: change.proposed_deadline_text, due_date: change.proposed_due_date }));
      setState("updated");
    } catch (err) {
      setState("open");
      setError(err instanceof Error ? err.message : "Could not update the task. Try again.");
    }
  }

  return (
    <section className="info-card" aria-label={"Date change for " + change.task_title}>
      <h3><ArrowRightLeft size={16} /> This email changes a date</h3>
      <p className="text-muted mt-1">“{change.task_title}” is saved with {currentDateLabel(change)}. This email now says {proposedDateLabel(change)}.</p>
      <div className="compare mt-3">
        <div>
          <h4>Your saved task</h4>
          <strong>{change.task_title}</strong>
          <blockquote>{change.task_source_sentence ? `“${change.task_source_sentence}”` : "You added this task yourself."}</blockquote>
          <p>Date: {currentDateLabel(change)}</p>
        </div>
        <div className="new">
          <h4>This email</h4>
          <blockquote>“{change.source_sentence}”</blockquote>
          <p>Date: {proposedDateLabel(change)}</p>
        </div>
      </div>
      {state === "updated" ? (
        <p role="status" className="mt-3 flex items-center gap-2 text-emerald-700"><Check size={16} /> Updated to {proposedDateLabel(change)}.</p>
      ) : state === "kept" ? (
        <p role="status" className="mt-3 text-muted">Kept {currentDateLabel(change)}.</p>
      ) : (
        <div className="flex flex-wrap gap-2 mt-3">
          <Button variant="primary" size="sm" loading={state === "saving"} onClick={() => void accept()}>
            Change to {proposedDateLabel(change)}
          </Button>
          <Button variant="ghost" size="sm" disabled={state === "saving"} onClick={() => setState("kept")}>Keep {currentDateLabel(change)}</Button>
        </div>
      )}
      {error && <p role="alert" className="text-xs text-red-700 mt-2">{error}</p>}
    </section>
  );
}
