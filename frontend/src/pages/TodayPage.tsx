import { Button } from "../components/ui";
import { useCallback, useEffect, useRef, useState } from "react";
import { CalendarClock, Clock, Newspaper, Sparkles, Sun } from "lucide-react";
import { TaskRow } from "../components/TaskRow";
import { apiClient } from "../services/api";
import { calendarNotice, dayTimeline, groupTasks, localDateString, slotLabel, summaryLines } from "../services/schedule";
import { getBriefingAiConsent, setBriefingAiConsent } from "../services/preferences";
import { useAppStore } from "../store/appStore";
import { useAuth } from "../store/authStore";
import type { CalendarWriteStatus, DailyBriefing, TaskItem } from "../types";

export function TodayPage({ onOpenMessage, onSettings }: { onOpenMessage: (id: string) => void; onSettings: () => void }) {
  const { putTask, removeTask } = useAppStore();
  const { user } = useAuth();
  const [briefing, setBriefing] = useState<DailyBriefing | null>(null);
  const [error, setError] = useState(false);
  const [updating, setUpdating] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [writeStatus, setWriteStatus] = useState<CalendarWriteStatus | null>(null);
  const date = localDateString();
  // Optional Gemini summary. It is written only when the person presses the button, and only after they agree.
  const [ai, setAi] = useState<{ text: string } | null>(null);
  const [aiStep, setAiStep] = useState<"idle" | "asking" | "working">("idle");
  const [aiNote, setAiNote] = useState<string | null>(null);
  const [aiAllowed, setAiAllowed] = useState(() => getBriefingAiConsent(user?.id));
  const [aiAvailable, setAiAvailable] = useState(false); // whether this server can use Gemini at all
  const autoTried = useRef(false);

  const load = useCallback(async (signal?: AbortSignal) => {
    setError(false);
    try {
      const data = await apiClient.getTodayBriefing(date, signal);
      if (!signal?.aborted) setBriefing(data);
    } catch {
      if (!signal?.aborted) setError(true);
    }
  }, [date]);

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load, attempt]);

  useEffect(() => {
    const controller = new AbortController();
    apiClient.getCalendarWriteStatus(controller.signal).then(setWriteStatus).catch(() => {});
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    apiClient.getAccountSummary(controller.signal).then(account => setAiAvailable(account.external_ai_available)).catch(() => {});
    return () => controller.abort();
  }, []);

  // The summary describes the data it was written from, so a changed briefing makes it stale.
  useEffect(() => { setAi(null); }, [briefing]);

  // On opening the page: write the summary straight away if the person has already agreed, otherwise ask once.
  // Only the first load does this. Later changes (ticking a task) wait for the button, so nothing is sent repeatedly.
  useEffect(() => {
    if (!briefing || !aiAvailable || autoTried.current || !user) return;
    autoTried.current = true;
    if (aiAllowed) void writeWithGemini(true);
    else setAiStep("asking");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [briefing, aiAvailable]);

  async function writeWithGemini(automatic = false) {
    if (!user) return;
    setAiStep("working");
    setAiNote(null);
    try {
      const result = await apiClient.getBriefingAiSummary(date, true);
      if (result.summary) setAi({ text: result.summary });
      else if (result.fallback_reason === "not_available") {
        if (!automatic) setAiNote("Gemini is not set up on this server, so the summary above stays as it is.");
      } else setAiNote("Gemini could not write the summary right now. The summary above is still correct.");
    } catch {
      setAiNote("Gemini could not be reached. The summary above is still correct.");
    } finally {
      setAiStep("idle");
    }
  }

  function chooseGemini() {
    if (aiAllowed) void writeWithGemini();
    else setAiStep("asking");
  }

  function allowGemini() {
    if (!user) return;
    setBriefingAiConsent(user.id, true);
    setAiAllowed(true);
    void writeWithGemini();
  }

  function stopAllowingGemini() {
    if (user) setBriefingAiConsent(user.id, false);
    setAiAllowed(false);
    setAi(null);
    setAiNote("Gemini will ask again before it writes another summary.");
  }

  async function toggle(task: TaskItem) {
    setUpdating(task.id);
    try {
      putTask(await apiClient.toggleTask(task.id, !task.completed));
      await load();
    } catch {
      setError(true);
    } finally {
      setUpdating(null);
    }
  }

  const groups = briefing ? groupTasks(briefing) : null;
  const notice = calendarNotice(briefing?.calendar_status);
  const shown = new Set(groups ? [...groups.overdue, ...groups.dueToday, ...groups.needsDate].map(t => t.id) : []);
  // Tasks planned for today that are not overdue or due today get their own group, so their time can be changed here.
  const planned = briefing ? (briefing.scheduled ?? []).filter(t => !t.completed && !shown.has(t.id)) : [];
  const plannedIds = new Set(planned.map(t => t.id));
  const others = briefing ? briefing.tasks.filter(t => !t.completed && !shown.has(t.id) && !plannedIds.has(t.id)) : [];
  const row = (task: TaskItem) => (
    <TaskRow key={task.id} task={task} busy={!!updating} onToggle={t => void toggle(t)}
      onSaved={saved => { putTask(saved); void load(); }}
      onDeleted={id => { removeTask(id); void load(); }} onOpenMessage={onOpenMessage}
      scheduling={{ calendar: writeStatus, slots: briefing?.free_slots ?? [], onOpenSettings: onSettings }} />
  );
  // A group with nothing in it takes no space. The summary above already says when nothing is due.
  const section = (title: string, items: TaskItem[]) => items.length === 0 ? null : (
    <section className="panel" aria-label={title}>
      <h2 className="heading">{title} <span className="count">{items.length}</span></h2>
      <ul className="grid gap-3 mt-3">{items.map(row)}</ul>
    </section>
  );
  const timeline = briefing ? dayTimeline(briefing) : [];
  const hasCalendar = briefing?.calendar_status === "connected" || briefing?.calendar_status === "sample";

  return (
    <>
      <div className="intro">
        <div>
          <h1>Daily briefing</h1>
          <p>{new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" })}.</p>
        </div>
      </div>
      {error && <p role="alert" className="text-red-700 mb-3">Couldn’t load today’s view. <Button variant="text" onClick={() => setAttempt(a => a + 1)}>Retry</Button></p>}
      {!briefing && !error && <p role="status" className="text-muted">Loading today…</p>}
      {briefing && groups && (
        <div className="grid gap-6">
          {notice && (
            <p role="status" className="text-sm text-muted">
              {notice.text} {notice.action && <Button variant="text" onClick={onSettings}>{notice.action === "reconnect" ? "Reconnect in Settings" : "Open Settings"}</Button>}
            </p>
          )}
          <section className="panel" aria-label="Daily briefing">
            <h2 className="heading"><span className="tile"><Newspaper /></span>At a glance</h2>
            <ul className="grid gap-1.5 mt-3 text-sm">
              {summaryLines(briefing).map((line, index) => <li key={index}>{line}</li>)}
            </ul>
            {!aiAvailable ? null : ai ? (
              <div className="mt-4 rounded-xl border border-line bg-accent-soft/40 p-4" role="region" aria-label="Gemini summary">
                <p className="heading text-base"><span className="tile"><Sparkles /></span>Written by Gemini</p>
                <p className="mt-2 text-sm">{ai.text}</p>
                <p className="text-xs text-muted mt-2">
                  Gemini can make mistakes. Check it against the list below.{" "}
                  <Button variant="text" onClick={() => setAi(null)}>Hide</Button>{" "}
                  <Button variant="text" onClick={stopAllowingGemini}>Stop allowing Gemini</Button>
                </p>
              </div>
            ) : aiStep === "asking" ? (
              <div className="mt-4 rounded-xl border border-line p-4" role="region" aria-label="Allow Gemini">
                <p className="text-sm font-medium">Send today’s titles and times to Gemini?</p>
                <p className="text-sm text-muted mt-1">
                  Gemini is Google’s AI service. It would receive the titles and times of today’s events, and the titles and dates of your open tasks.
                  Email text, task source sentences and your name are not sent, and nothing is stored. It runs only when you press the button.
                </p>
                <div className="flex flex-wrap gap-2 mt-3">
                  <Button variant="primary" size="sm" onClick={allowGemini}>Allow and write summary</Button>
                  <Button variant="secondary" size="sm" onClick={() => setAiStep("idle")}>Cancel</Button>
                </div>
              </div>
            ) : (
              <div className="mt-4 flex flex-wrap items-center gap-3">
                <Button variant="secondary" size="sm" disabled={aiStep === "working"} onClick={chooseGemini}>
                  <Sparkles size={16} />{aiStep === "working" ? "Writing…" : aiAllowed ? "Write again with Gemini" : "Write with Gemini"}
                </Button>
                <span className="text-xs text-muted">
                  {aiAllowed ? "Gemini writes this summary when you open the page. The lines above come from simple rules."
                    : "Optional. The lines above come from simple rules and never leave this app."}
                </span>
              </div>
            )}
            {aiAvailable && aiNote && <p role="status" className="text-sm text-muted mt-3">{aiNote}</p>}
          </section>
          {(hasCalendar || timeline.length > 0) && (
            <div className={"grid gap-6" + (hasCalendar ? " md:grid-cols-2" : "")}>
              <section className="panel" aria-label="Your day">
                <h2 className="heading"><span className="tile"><CalendarClock /></span>Your day <span className="count">{timeline.length}</span></h2>
                {timeline.length === 0 && <p className="text-sm text-muted mt-2">No events or planned tasks today.</p>}
                <ul className="grid gap-2 mt-3">
                  {timeline.map(item => (
                    <li key={item.id} className="flex gap-3 text-sm">
                      <span className="text-muted w-28 shrink-0">{item.label}</span>
                      <span className={"min-w-0 " + (item.kind === "task" ? "font-medium" : "")}>
                        {item.title}
                        <span className={"text-xs ml-2 " + (item.kind === "task" ? "text-accent-deep" : "text-muted")}>
                          {item.kind === "task" ? (item.onCalendar ? "Nexora task · on calendar" : "Nexora task") : "Google Calendar"}
                        </span>
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
              {hasCalendar && (
                <section className="panel" aria-label="Free time">
                  <h2 className="heading"><span className="tile"><Clock /></span>Free time <span className="count">{briefing.free_slots?.length ?? 0}</span></h2>
                  <p className="text-xs text-muted mt-1">Between 09:00 and 18:00, gaps of 30 minutes or more. Planned tasks count as busy.</p>
                  {!briefing.free_slots?.length && <p className="text-sm text-muted mt-2">No free gaps left today.</p>}
                  <ul className="grid gap-2 mt-3 text-sm">
                    {briefing.free_slots?.map(slot => <li key={slot.start_iso}>{slotLabel(slot)}</li>)}
                  </ul>
                </section>
              )}
            </div>
          )}
          {section("Overdue", groups.overdue)}
          {section("Due today", groups.dueToday)}
          {section("Needs a date", groups.needsDate)}
          {section("Planned today", planned)}
          {section("Later, no exact date", others)}
          {briefing.tasks.length === 0 && (
            <div className="empty"><Sun /><h3>No tasks yet</h3><p className="text-sm text-muted">Review an email to add tasks.</p></div>
          )}
        </div>
      )}
    </>
  );
}
