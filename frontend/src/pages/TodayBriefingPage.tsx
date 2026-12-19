import { Button } from "../components/ui";
import { useEffect, useState } from "react";
import { ListChecks, Mail } from "lucide-react";
import { TaskRow } from "../components/TaskRow";
import { apiClient } from "../services/api";
import { sortTasks } from "../services/taskOrder";
import { useAppStore } from "../store/appStore";

export function TodayBriefingPage({ onReview, onOpenMessage }: { onReview: () => void; onOpenMessage: (id: string) => void }) {
  const { tasks, putTask, removeTask, refresh } = useAppStore();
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

  async function toggle(task: { id: string; completed: boolean }) {
    const { id, completed } = { id: task.id, completed: !task.completed };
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
        <div><h1>My tasks</h1><p>Every task you approved, soonest due date first. Open a task's arrow to see the sentence it came from.</p></div>
      </div>
      <section className="panel">
        <div className="panel-heading">
          <h2 className="heading"><span className="tile"><ListChecks /></span>
            Tasks <span className="count">{tasks.length}</span>
          </h2>
          <Button variant="quiet" size="sm" icon={<Mail />} onClick={onReview}>Review email</Button>
        </div>
        {error && <p role="alert" className="text-red-700">Couldn’t sync tasks. Check the local API. <Button variant="text" onClick={() => setAttempt(a => a + 1)}>Retry</Button></p>}
        {!loading && !tasks.length && !error && (
          <div className="empty"><ListChecks/><h3>No tasks yet</h3>
            <Button variant="primary" size="sm" icon={<Mail />} onClick={onReview}>Review an email to add tasks</Button>
          </div>
        )}
        {loading && <p role="status" className="text-muted">Loading tasks…</p>}
        <ul className="grid gap-3">
          {sortTasks(tasks).map(task => (
            <TaskRow key={task.id} task={task} busy={loading || !!updating} onToggle={toggle}
              onSaved={putTask} onDeleted={removeTask} onOpenMessage={onOpenMessage} />
          ))}
        </ul>
      </section>
    </>
  );
}
