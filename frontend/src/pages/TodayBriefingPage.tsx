import { useEffect, useState } from "react";
import { ListChecks, Mail } from "lucide-react";
import { Deadline } from "../components/SuggestionList";
import { apiClient } from "../services/api";
import { useAppStore } from "../store/appStore";

export function TodayBriefingPage({ onReview }: { onReview: () => void }) {
  const { tasks, setTasks } = useAppStore();
  const [error, setError] = useState(false);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const date = new Date().toLocaleDateString("sv-SE");
    apiClient.getTodayBriefing(date)
      .then(data => { if (active) setTasks(data.tasks); })
      .catch(() => { if (active) setError(true); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [setTasks]);

  async function toggle(id: string, completed: boolean) {
    setUpdating(id);
    setError(false);
    try {
      const updated = await apiClient.toggleTask(id, completed);
      setTasks(current => current.map(t => t.id === id ? updated : t));
    } catch {
      setError(true);
    } finally {
      setUpdating(null);
    }
  }

  return (
    <>
      <div className="intro">
        <div><h1>My tasks</h1><p>Tasks stay here until the local server restarts.</p></div>
      </div>
      <section className="panel">
        <div className="panel-heading">
          <h2 className="heading"><span className="tile"><ListChecks /></span>
            Tasks <span className="count">{tasks.length}</span>
          </h2>
          <button className="link flex items-center gap-2" onClick={onReview}><Mail size={16} /> Review email</button>
        </div>
        {error && <p role="alert" className="text-red-700">Couldn’t sync tasks. Check the local API and retry.</p>}
        {!loading && !tasks.length && !error && (
          <div className="empty"><ListChecks/><h3>No tasks yet</h3>
            <button className="link" onClick={onReview}>Review an email to add tasks</button>
          </div>
        )}
        {loading && <p className="text-muted">Loading tasks…</p>}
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
