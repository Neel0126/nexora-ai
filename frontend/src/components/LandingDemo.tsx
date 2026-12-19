import { Check, Mail, ListChecks, Sun } from "lucide-react";
import { useState } from "react";
import { Button } from "./ui";

type Sentence = { text: string; task?: "form" | "budget"; note?: string };

const EMAIL: Sentence[] = [
  { text: "Hi Sam, thanks for the notes yesterday." },
  { text: "Please send the signed form by Friday 9 AM.", task: "form" },
  { text: "Can you also share the budget with Meera?", task: "budget" },
  { text: "I will book the room once it is in.", note: "Priya is doing this" },
];

const TASKS = {
  form: { title: "Send the signed form", due: "by Friday 9 AM", dated: true },
  budget: { title: "Share the budget with Meera", due: "date not set", dated: false },
} as const;
type TaskId = keyof typeof TASKS;

// Sample events for the "Your Friday" strip. They stand in for the Google Calendar events the real app reads.
const SAMPLE_EVENTS = [
  { time: "10:00–10:30", title: "Team stand-up" },
  { time: "14:00–15:30", title: "Design review" },
];
const ORDER: TaskId[] = ["form", "budget"];

/** A working example of the product: hover a task to see the sentence it came from, then keep the ones you want. */
export function LandingDemo() {
  const [active, setActive] = useState<TaskId | null>(null);
  const [picked, setPicked] = useState<Record<TaskId, boolean>>({ form: true, budget: true });
  const [added, setAdded] = useState(false);
  const count = ORDER.filter(id => picked[id]).length;
  // The day strip only gains tasks after the visitor approves them, like the real Daily briefing.
  const kept = (id: TaskId) => added && picked[id];
  const summary = !added
    ? "Approve a task above and watch it join your day."
    : [`${SAMPLE_EVENTS.length} events today.`,
        kept("form") ? "Focus: Send the signed form (due today)." : "Nothing is due today.",
        kept("budget") ? "1 task still needs a date." : ""].filter(Boolean).join(" ");

  return (
    <section className="demo" id="example" aria-labelledby="demo-title">
      <h2 id="demo-title" className="sr-only">Live example</h2>
      <ol className="demo-states" aria-label="Sample workflow: what happens to an email">
        <li data-done="true">Email</li>
        <li data-done="true">Suggested</li>
        <li data-done={added ? "true" : undefined} aria-current={!added ? "step" : undefined}>Approved by you</li>
        <li data-done={added ? "true" : undefined}>On your day</li>
        <li className="demo-sample">Sample workflow, not your data</li>
      </ol>
      <div className="demo-pane demo-mail">
        <p className="demo-label"><Mail size={15} /> From Priya · Project handover</p>
        <p className="demo-body">
          {EMAIL.map(({ text, task, note }) => (
            <span key={text}>
              <span className={task ? "src" : "plain"} data-on={task && active === task ? "true" : undefined}
                data-dim={active && task !== active ? "true" : undefined}>{text}</span>{" "}
              {note && <span className="skip-note">Not a task: {note}</span>}
            </span>
          ))}
        </p>
      </div>

      <div className="demo-pane demo-tasks" aria-live="polite">
        {!added ? (
          <>
            <p className="demo-label"><ListChecks size={15} /> Suggested tasks</p>
            <ul className="demo-list">
              {ORDER.map(id => (
                <li key={id} data-on={active === id ? "true" : undefined}
                  onMouseEnter={() => setActive(id)} onMouseLeave={() => setActive(null)}
                  onFocus={() => setActive(id)} onBlur={() => setActive(null)}>
                  <label>
                    <input type="checkbox" checked={picked[id]}
                      onChange={() => setPicked({ ...picked, [id]: !picked[id] })} />
                    <span className="box"><Check size={13} strokeWidth={3} /></span>
                    <span className="min-w-0">
                      <span className="task-title">{TASKS[id].title}</span>
                      <span className={"deadline mt-1.5 " + (TASKS[id].dated ? "dated" : "")}>{TASKS[id].due}</span>
                    </span>
                  </label>
                </li>
              ))}
            </ul>
            <Button variant="primary" size="md" block disabled={count === 0} onClick={() => setAdded(true)}>
              {count === 0 ? "Choose a task to keep" : `Add ${count} to my tasks`}
            </Button>
            <p className="demo-hint">Try it: point at a task to see its source in the email. Nothing is saved until you press the button.</p>
          </>
        ) : (
          <>
            <p className="demo-label"><ListChecks size={15} /> Your tasks</p>
            <ul className="demo-list kept">
              {ORDER.filter(id => picked[id]).map(id => (
                <li key={id}><span className="done"><Check size={13} strokeWidth={3} /></span>
                  <span><span className="task-title">{TASKS[id].title}</span>
                    <span className="deadline mt-1.5">{TASKS[id].due}</span></span></li>
              ))}
            </ul>
            <p className="demo-hint">{count < ORDER.length ? "Kept because you approved them. The task you left out was never added." : "Kept because you approved them."}</p>
            <Button variant="quiet" size="sm" onClick={() => { setAdded(false); setPicked({ form: true, budget: true }); }}>Start over</Button>
          </>
        )}
      </div>

      <div className="demo-pane demo-day" aria-live="polite">
        <p className="demo-label"><Sun size={15} /> Your Friday <span className="font-normal">· sample day</span></p>
        <ul className="day-list">
          {kept("form") && (
            <li className="mine"><span className="t">By 9:00</span><span>{TASKS.form.title}</span><span className="tag">Nexora task</span></li>
          )}
          {SAMPLE_EVENTS.map(event => (
            <li key={event.title}><span className="t">{event.time}</span><span>{event.title}</span><span className="tag">Google Calendar</span></li>
          ))}
          {kept("budget") && (
            <li className="mine"><span className="t">No date</span><span>{TASKS.budget.title}</span><span className="tag">Nexora task</span></li>
          )}
        </ul>
        <p className="demo-hint"><strong className="font-medium text-ink">{summary}</strong>{added && " Written by simple rules, the same way Daily briefing does it."}</p>
      </div>
    </section>
  );
}
