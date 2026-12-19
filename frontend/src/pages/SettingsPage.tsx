import { useEffect, useState } from "react";
import { LoaderCircle, ShieldCheck, Trash2 } from "lucide-react";
import { CalendarPanel } from "../components/CalendarPanel";
import { GmailPanel } from "../components/GmailPanel";
import { apiClient } from "../services/api";
import { getExternalAiConsent, setExternalAiConsent } from "../services/preferences";
import { useAuth } from "../store/authStore";
import type { AccountSummary, DeleteDataResult } from "../types";

export function SettingsPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<AccountSummary | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [allowAi, setAllowAi] = useState(() => getExternalAiConsent(user?.id));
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
  }

  async function deleteData() {
    setDeleting(true);
    setDeleteError(null);
    try {
      const done = await apiClient.deleteAccountData();
      if (user) setExternalAiConsent(user.id, false);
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
          {" "}All sessions were ended.
        </p>
        <button className="link mt-4" onClick={() => window.location.reload()}>Continue</button>
      </section>
    );
  }

  return (
    <>
      <div className="intro"><div><h1>Settings</h1><p>Your connections, what leaves this app, and your saved data.</p></div></div>

      <GmailPanel needsReconnect={false} onChange={() => setVersion(n => n + 1)} />
      <CalendarPanel onChange={() => setVersion(n => n + 1)} />

      <section className="panel mt-6">
        <h2 className="heading"><span className="tile"><ShieldCheck /></span>AI processing</h2>
        <p className="mt-3 text-sm">
          By default every email is reviewed <strong>on this server with local rules</strong>. Nothing is sent to an outside company.
        </p>
        <p className="mt-2 text-sm text-muted">
          If you turn this on, the text of the email you review (up to 20,000 characters, including names or
          details it contains) is sent to Google's Gemini service to find tasks. It is sent only when you press
          Analyze, never in the background. Gemini can make mistakes, so you still approve every task.
          If Gemini is unavailable, the review falls back to local rules.
        </p>
        {summary && !summary.external_ai_available && (
          <p className="mt-2 text-sm text-muted">This server is not set up for Gemini, so reviews stay local whatever you choose.</p>
        )}
        <label className="mt-4 flex items-start gap-3 cursor-pointer">
          <input type="checkbox" checked={allowAi} onChange={event => changeAi(event.target.checked)} />
          <span>Let Gemini read the emails I review <span className="text-muted text-sm">(saved in this browser, for this account)</span></span>
        </label>
        <p className="mt-3 text-sm font-medium">{allowAi ? "Reviews may use Gemini." : "Local review only."}</p>
      </section>

      <section className="panel mt-6">
        <h2 className="heading"><span className="tile"><Trash2 /></span>Delete my data</h2>
        <p className="mt-3 text-sm">
          Removes all your saved tasks{summary ? ` (${summary.task_count} now)` : ""}, disconnects Gmail and Calendar and revokes
          their access at Google, and signs you out everywhere. Email text is never stored, only the tasks you added.
          This cannot be undone.
        </p>
        {loadError && <p role="alert" className="mt-2 text-sm text-red-700">Could not load your account details. <button className="link" onClick={() => setVersion(n => n + 1)}>Retry</button></p>}
        {!confirming ? (
          <button className="link text-red-700 mt-4" onClick={() => { setDeleteError(null); setConfirming(true); }}>Delete my data…</button>
        ) : (
          <div role="alertdialog" aria-label="Confirm deleting your data" className="mt-4 flex flex-wrap items-center gap-4 text-sm">
            <span className="font-medium">Delete everything Nexora holds for {user?.email || "this account"}?</span>
            <button className="link text-red-700 flex items-center gap-1" disabled={deleting} onClick={() => void deleteData()}>
              {deleting && <LoaderCircle className="animate-spin" size={13} />} Yes, delete it all
            </button>
            <button className="link" disabled={deleting} onClick={() => setConfirming(false)}>Cancel</button>
          </div>
        )}
        {deleteError && <p role="alert" className="mt-2 text-sm text-red-700">{deleteError}</p>}
      </section>
    </>
  );
}
