import { useState } from "react";
import { ListTree } from "lucide-react";
import { Button } from "./ui";
import { apiClient } from "../services/api";
import { minutesLabel, stepReady, toggleStep } from "../services/insights";
import type { StepSuggestion, Subtask, TaskItem } from "../types";

const titleOf = (steps: Subtask[], id: string) => steps.find(s => s.id === id)?.title ?? id;

function StepList({ steps, children }: { steps: Subtask[]; children: (step: Subtask) => React.ReactNode }) {
  return (
    <ul className="steps" aria-label="Steps">
      {steps.map((step, index) => (
        <li key={step.id}>{children(step)}
          <span className="min-w-0">
            <span className={step.done ? "line-through text-muted" : ""}>{index + 1}. {step.title}</span>
            <span className="text-xs text-muted ml-2">about {minutesLabel(step.effort_minutes)}</span>
            {step.depends_on.length > 0 && !step.done &&
              <span className="waits block">After: {step.depends_on.map(id => titleOf(steps, id)).join("; ")}</span>}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Break a task into a few ordered steps. The person picks which steps to keep, then ticks them off in order. */
export function StepsPanel({ task, disabled, onSaved }: { task: TaskItem; disabled?: boolean; onSaved: (task: TaskItem) => void }) {
  const saved = task.subtasks ?? [];
  const [preview, setPreview] = useState<StepSuggestion | null>(null);
  const [chosen, setChosen] = useState<string[]>([]);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function suggest() {
    setWorking(true);
    setError(null);
    try {
      const result = await apiClient.suggestSteps(task.id);
      setPreview(result);
      setChosen(saved.length ? saved.map(s => s.id) : result.steps.map(s => s.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not suggest steps. Try again.");
    } finally {
      setWorking(false);
    }
  }

  async function save() {
    setWorking(true);
    setError(null);
    try {
      onSaved(await apiClient.saveSteps(task.id, chosen));
      setPreview(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the steps. Try again.");
    } finally {
      setWorking(false);
    }
  }

  async function tick(id: string) {
    const next = toggleStep(saved, id);
    if (next === saved) return;
    setWorking(true);
    setError(null);
    try {
      onSaved(await apiClient.setSteps(task.id, next));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update the step. Try again.");
    } finally {
      setWorking(false);
    }
  }

  const left = saved.filter(s => !s.done).reduce((sum, s) => sum + s.effort_minutes, 0);
  return (
    <div className="ml-8 mt-3 text-sm" role="group" aria-label={"Steps for " + task.title}>
      {preview ? (
        <div>
          <p className="font-medium">Pick the steps you want ({minutesLabel(preview.steps.filter(s => chosen.includes(s.id)).reduce((n, s) => n + s.effort_minutes, 0))})</p>
          <StepList steps={preview.steps}>
            {step => <input type="checkbox" aria-label={step.title} checked={chosen.includes(step.id)} disabled={working}
              onChange={() => setChosen(chosen.includes(step.id) ? chosen.filter(id => id !== step.id) : [...chosen, step.id])} />}
          </StepList>
          <div className="flex gap-2 mt-3">
            <Button variant="primary" size="sm" loading={working} disabled={chosen.length === 0} onClick={() => void save()}>
              Save {chosen.length} {chosen.length === 1 ? "step" : "steps"}
            </Button>
            <Button variant="ghost" size="sm" disabled={working} onClick={() => setPreview(null)}>Cancel</Button>
          </div>
        </div>
      ) : saved.length > 0 ? (
        <div>
          <p className="text-muted">{saved.filter(s => s.done).length} of {saved.length} steps done{left > 0 ? `, about ${minutesLabel(left)} left` : ""}.</p>
          <StepList steps={saved}>
            {step => <input type="checkbox" aria-label={step.title} checked={step.done}
              disabled={disabled || working || (!step.done && !stepReady(step, saved))} onChange={() => void tick(step.id)} />}
          </StepList>
          <Button variant="ghost" size="sm" className="mt-2" disabled={disabled || working} onClick={() => void suggest()}>Change steps</Button>
        </div>
      ) : (
        <Button variant="ghost" size="sm" icon={<ListTree />} loading={working} disabled={disabled} onClick={() => void suggest()}>Break into steps</Button>
      )}
      {error && <p role="alert" className="text-xs text-red-700 mt-2">{error}</p>}
    </div>
  );
}
