import { useEffect, useState } from "react";
import { ListChecks, Mail } from "lucide-react";
import { Deadline } from "../components/SuggestionList";
import { apiClient } from "../services/api";
import { useAppStore } from "../store/appStore";

export function TodayBriefingPage({ onReview }: { onReview: () => void }) {
  const { tasks, putTask, refresh } = useAppStore();
  const [error, setError] = useState(false);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState<string | null>(null);

  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const date = new Date().toLocaleDateString("sv-SE");
    setLoading(true);
    setError(false);
    refresh(signal, date)
      .catch(() => { if (!signal.aborted) setError(true); })
      .finally(() => { if (!signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [refresh, attempt]);

  async function toggle(id: string, completed: boolean) {
    setUpdating(id);
    setError(false);
    try {
      const updated = await apiClient.toggleTask(id, completed);
      putTask(updated);
    } catch {
      setError(true);
    } finally {
      setUpdating(null);
    }
  }

  return (
    <>
      <div className="intro">
        <div><h1>My tasks</h1><p>Saved to your account when MongoDB is on, otherwise until the local server restarts. Calendar is not connected.</p></div>
      </div>
      <section className="panel">
        <div className="panel-heading">
          <h2 className="heading"><span className="tile"><ListChecks /></span>
            Tasks <span className="count">{tasks.length}</span>
          </h2>
          <button className="link flex items-center gap-2" onClick={onReview}><Mail size={16} /> Review email</button>
        </div>
        {error && <p role="alert" className="text-red-700">Couldn’t sync tasks. Check the local API. <button className="link" onClick={() => setAttempt(a => a + 1)}>Retry</button></p>}
        {!loading && !tasks.length && !error && (
          <div className="empty"><ListChecks/><h3>No tasks yet</h3>
            <button className="link" onClick={onReview}>Review an email to add tasks</button>
          </div>
        )}
        {loading && <p role="status" className="text-muted">Loading tasks…</p>}
        <ul className="grid gap-3">
          {tasks.map(task => (
            <li key={task.id} className="suggestion flex items-center justify-between gap-3">
              <label className="flex items-start gap-3 cursor-pointer">
                <input type="checkbox" checked={task.completed} disabled={loading || !!updating}
                  onChange={() => toggle(task.id, !task.completed)} />
                <span className={task.completed ? "line-through text-muted" : "task-title"}>{task.title}</span>
              </label>
              <Deadline text={task.deadline_text} />
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
