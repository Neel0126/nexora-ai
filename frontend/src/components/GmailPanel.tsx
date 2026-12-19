import { useCallback, useEffect, useState } from "react";
import { LoaderCircle, Mail, Unplug } from "lucide-react";
import { apiClient } from "../services/api";
import { useAuth } from "../store/authStore";
import type { GmailStatus } from "../types";

/** Read-only Gmail connection. Shown only for Google sign-in. */
export function GmailPanel({ needsReconnect, onChange }: { needsReconnect: boolean; onChange: () => void }) {
  const { status, error } = useAuth();
  const [gmail, setGmail] = useState<GmailStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const google = status?.mode === "google";

  useEffect(() => {
    if (!google) return;
    const controller = new AbortController();
    apiClient.getGmailStatus(controller.signal).then(setGmail).catch(() => {});
    return () => controller.abort();
  }, [google]);

  const disconnect = useCallback(async () => {
    setBusy(true);
    setProblem(null);
    try {
      const result = await apiClient.disconnectGmail();
      setGmail(current => (current ? { ...current, connected: false } : current));
      setNotice(result.revoked
        ? "Gmail disconnected and access revoked at Google."
        : "Gmail disconnected here. Google could not be reached to revoke it; you can also remove Nexora at myaccount.google.com/permissions.");
      onChange();
    } catch (err) {
      setProblem(err instanceof Error ? err.message : "Could not disconnect. Try again.");
    } finally {
      setBusy(false);
    }
  }, [onChange]);

  if (!google || !gmail) return null;
  const connectLabel = needsReconnect ? "Reconnect Gmail" : "Connect Gmail";
  return (
    <section className="panel mb-4 flex flex-wrap items-center gap-3" aria-label="Gmail connection">
      <Mail size={18} className="shrink-0" />
      {!gmail.available && <p className="text-sm text-muted">Gmail is not set up on this server. Sample messages are shown.</p>}
      {gmail.available && gmail.connected && !needsReconnect && (
        <>
          <p className="text-sm">Gmail connected (read-only). Nexora never sends, changes or deletes mail.</p>
          <button className="ml-auto flex items-center gap-1.5 text-[13px] font-medium text-muted hover:text-red-600"
            disabled={busy} onClick={() => void disconnect()}>
            {busy ? <LoaderCircle className="animate-spin" size={15} /> : <Unplug size={15} />} Disconnect
          </button>
        </>
      )}
      {gmail.available && (!gmail.connected || needsReconnect) && (
        <>
          <p className="text-sm text-muted">
            {needsReconnect ? "Gmail permission expired." : "Sample messages are shown until you connect Gmail."} Read-only access to the messages you choose.
          </p>
          <a className="primary ml-auto" href="/api/v1/auth/gmail/connect">{connectLabel}</a>
        </>
      )}
      {notice && <p role="status" className="basis-full text-sm text-muted">{notice}</p>}
      {(problem || error) && <p role="alert" className="basis-full text-sm text-red-700">{problem || error}</p>}
    </section>
  );
}
