import { Button } from "../components/ui";
import { useEffect, useState } from "react";
import { LogOut, ShieldCheck, Trash2, UserRound } from "lucide-react";
import { CalendarPanel } from "../components/CalendarPanel";
import { CalendarWritePanel } from "../components/CalendarWritePanel";
import { GmailPanel } from "../components/GmailPanel";
import { ActivityLog } from "../components/ActivityLog";
import { apiClient } from "../services/api";
import { getBriefingAiConsent, getExternalAiConsent, setBriefingAiConsent, setExternalAiConsent } from "../services/preferences";
import { useAuth } from "../store/authStore";
import type { AccountSummary, DeleteDataResult } from "../types";

export function SettingsPage() {
  const { user, signOut } = useAuth();
  const [summary, setSummary] = useState<AccountSummary | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [allowAi, setAllowAi] = useState(() => getExternalAiConsent(user?.id));
  const [allowBriefing, setAllowBriefing] = useState(() => getBriefingAiConsent(user?.id));
  const [signingOut, setSigningOut] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [result, setResult] = useState<DeleteDataResult | null>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(false);
    apiClient.getAccountSummary(controller.signal).then(setSummary)
      .catch(() => { if (!controller.signal.aborted) setLoadError(true); });
    return () => controller.abort();
  }, [version]);

  function changeAi(next: boolean) {
    if (!user) return;
    setExternalAiConsent(user.id, next);
    setAllowAi(next);
    void apiClient.recordConsent("email_review", next);
  }

  function changeBriefing(next: boolean) {
    if (!user) return;
    setBriefingAiConsent(user.id, next);
    setAllowBriefing(next);
    void apiClient.recordConsent("daily_summary", next);
  }

  async function deleteData() {
    setDeleting(true);
    setDeleteError(null);
    try {
      const done = await apiClient.deleteAccountData();
      if (user) { setExternalAiConsent(user.id, false); setBriefingAiConsent(user.id, false); setAllowAi(false); setAllowBriefing(false); }
      setResult(done);
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : "Could not delete your data. Nothing was confirmed deleted. Try again.");
    } finally {
      setDeleting(false);
    }
  }

  if (result) {
    return (
      <section className="panel" role="status">
        <h1 className="heading">Your data was deleted</h1>
        <p className="mt-3">
          {result.tasks_deleted} saved {result.tasks_deleted === 1 ? "task was" : "tasks were"} removed.
          {result.gmail_disconnected
            ? result.gmail_revoked ? " Gmail was disconnected and access was revoked at Google."
              : " Gmail was disconnected here. Google could not be reached to revoke access, so also remove Nexora at myaccount.google.com/permissions."
            : " Gmail was not connected."}
          {result.calendar_disconnected
            ? result.calendar_revoked ? " Calendar was disconnected and access was revoked at Google."
              : " Calendar was disconnected here. Google could not be reached to revoke access, so also remove Nexora at myaccount.google.com/permissions."
            : " Calendar was not connected."}
          {result.calendar_write_disconnected
            ? result.task_calendar_removed
              ? " The Nexora tasks calendar was removed from Google Calendar."
              : " Adding events was turned off, but the Nexora tasks calendar could not be removed. Delete it in Google Calendar if you want it gone."
            : ""}
          {" "}All sessions were ended.
        </p>
        <Button variant="primary" className="mt-4" onClick={() => window.location.reload()}>Continue</Button>
      </section>
    );
  }

  const geminiOff = !!summary && !summary.external_ai_available;
  const uses = [allowAi && "reviewing emails", allowBriefing && "the Daily briefing summary"].filter(Boolean).join(" and ");

  return (
    <>
      <div className="intro"><div><h1>Settings</h1><p>Your account, your connections, what leaves this app, and your saved data.</p></div></div>

      <section className="panel" aria-label="Account">
        <div className="flex flex-wrap items-center gap-4">
          <span className="tile"><UserRound /></span>
          <div className="mr-auto min-w-0">
            <p className="font-medium truncate">{user?.name || "Signed in"}</p>
            <p className="text-sm text-muted truncate">{user?.email}</p>
          </div>
          <Button variant="secondary" icon={<LogOut />} loading={signingOut}
            onClick={() => { setSigningOut(true); void signOut().finally(() => setSigningOut(false)); }}>Sign out</Button>
        </div>
      </section>

      <h2 className="settings-group">Connections</h2>
      <div className="settings-stack grid gap-6">
        <GmailPanel needsReconnect={false} onChange={() => setVersion(n => n + 1)} />
        <CalendarPanel onChange={() => setVersion(n => n + 1)} />
        <CalendarWritePanel onChange={() => setVersion(n => n + 1)} />
      </div>

      <h2 className="settings-group">AI and privacy</h2>
      <section className="panel" aria-label="AI and privacy">
        <h3 className="heading"><span className="tile"><ShieldCheck /></span>Gemini</h3>
        <p className="mt-3 text-sm">
          Everything runs <strong>on this server with simple rules</strong> and nothing is sent to an outside company, unless you turn on a switch below.
          Gemini is Google's AI service and can make mistakes, so you still approve every task. If Gemini is unavailable, the app falls back to its own rules.
        </p>
        {geminiOff && <p className="mt-2 text-sm text-muted">This server is not set up for Gemini, so everything stays local whatever you choose.</p>}

        <label className="mt-5 flex items-start gap-3 cursor-pointer">
          <input type="checkbox" className="mt-1" checked={allowAi} onChange={event => changeAi(event.target.checked)} />
          <span>
            Let Gemini read the emails I review
            <span className="block text-sm text-muted mt-0.5">
              The text of the email you review (up to 20,000 characters, including any names or details in it) is sent when you press Analyze, never in the background.
            </span>
          </span>
        </label>

        <label className="mt-4 flex items-start gap-3 cursor-pointer">
          <input type="checkbox" className="mt-1" checked={allowBriefing} onChange={event => changeBriefing(event.target.checked)} />
          <span>
            Let Gemini write my Daily briefing summary
            <span className="block text-sm text-muted mt-0.5">
              Each time you open Daily briefing, the titles and times of today's events and the titles and due dates of your open tasks are sent.
              Email text, task source sentences and your name are not sent.
            </span>
          </span>
        </label>

        <p className="mt-4 text-sm font-medium">{uses ? `Gemini may be used for ${uses}.` : "Nothing is sent to Gemini."}</p>
        <p className="mt-1 text-xs text-muted">Saved in this browser, for this account. Nexora does not store what is sent.</p>
      </section>

      <h2 className="settings-group">Activity</h2>
      <ActivityLog />

      <h2 className="settings-group">Your data</h2>
      <section className="panel" aria-label="Delete my data">
        <h3 className="heading"><span className="tile"><Trash2 /></span>Delete my data</h3>
        <p className="mt-3 text-sm">
          Removes all your saved tasks{summary ? ` (${summary.task_count} now)` : ""}, disconnects Gmail and Calendar, removes the Nexora tasks calendar if you made one, revokes
          their access at Google, clears your activity history, and signs you out everywhere. Email text is never stored, only the tasks you added.
          This cannot be undone.
        </p>
        {loadError && <p role="alert" className="mt-2 text-sm text-red-700">Could not load your account details. <Button variant="text" onClick={() => setVersion(n => n + 1)}>Retry</Button></p>}
        {!confirming ? (
          <Button variant="danger" className="mt-4" icon={<Trash2 />} onClick={() => { setDeleteError(null); setConfirming(true); }}>Delete my data…</Button>
        ) : (
          <div role="alertdialog" aria-label="Confirm deleting your data" className="mt-4 flex flex-wrap items-center gap-4 text-sm">
            <span className="font-medium">Delete everything Nexora holds for {user?.email || "this account"}?</span>
            <Button variant="danger" solid loading={deleting} onClick={() => void deleteData()}>Yes, delete it all</Button>
            <Button variant="ghost" disabled={deleting} onClick={() => setConfirming(false)}>Cancel</Button>
          </div>
        )}
        {deleteError && <p role="alert" className="mt-2 text-sm text-red-700">{deleteError}</p>}
      </section>
    </>
  );
}
