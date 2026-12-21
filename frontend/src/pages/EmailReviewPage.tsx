import { Button } from "../components/ui";
import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown, ListChecks, LoaderCircle, LockKeyhole, Mail, MousePointerClick, Pencil, Sparkles, SquarePen, Trash2 } from "lucide-react";
import { SuggestionList } from "../components/SuggestionList";
import { DateChangeCard } from "../components/DateChangeCard";
import { EventPreviewCard } from "../components/EventPreviewCard";
import { useEmailReview } from "../hooks/useEmailReview";
import { InboxList } from "../components/InboxList";
import { MailReader } from "../components/MailReader";
import { useAppStore } from "../store/appStore";
import { formatReceived, senderName } from "../services/dates";
import { GmailReconnectError, apiClient } from "../services/api";
import { getExternalAiConsent } from "../services/preferences";
import { useAuth } from "../store/authStore";
import type { InboxSummary } from "../types";

export function EmailReviewPage({ onViewTasks, openMessageId, onMessageOpened, active = true }: {
  onViewTasks: () => void;
  /** True while this page is showing. Coming back to it reloads the inbox, since Gmail may have changed in Settings. */
  active?: boolean;
  /** A task's "Open message" link asks for this message to be loaded. */
  openMessageId?: string | null;
  onMessageOpened?: () => void;
}) {
  const { user } = useAuth();
  const { tasks } = useAppStore();
  const addedCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const task of tasks) {
      if (task.source_type === "email" && task.source_message_id) {
        counts.set(task.source_message_id, (counts.get(task.source_message_id) ?? 0) + 1);
      }
    }
    return counts;
  }, [tasks]);
  const [body, setBody] = useState("");
  // Nothing is open when the page loads. Pasting is a choice the person makes.
  const [pasting, setPasting] = useState(false);
  const [saving, setSaving] = useState(false);
  const messageId = useRef<string | undefined>(undefined);
  const receivedAt = useRef<string | undefined>(undefined);
  const sender = useRef<string | undefined>(undefined);
  const subject = useRef<string | undefined>(undefined);
  const editor = useRef<HTMLTextAreaElement>(null);
  const results = useRef<HTMLElement>(null);
  const { review, loading, error, analyze, reset } = useEmailReview("", () => getExternalAiConsent(user?.id));
  const [inbox, setInbox] = useState<InboxSummary[]>([]);
  const [inboxError, setInboxError] = useState<string | null>(null);
  const [needsReconnect, setNeedsReconnect] = useState(false);
  const [inboxVersion, setInboxVersion] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const gmailInbox = inbox[0]?.source === "gmail";
  const inboxLabel = gmailInbox ? "Gmail inbox" : "Sample inbox";
  const count = Array.from(body).length;
  const tooLong = count > 20000;

  useEffect(() => {
    if (pasting && !selectedId) editor.current?.focus();
  }, [pasting, selectedId]);

  const showEditor = selectedId !== null || pasting;
  const wasActive = useRef(active);
  useEffect(() => {
    if (active && !wasActive.current) setInboxVersion(n => n + 1);
    wasActive.current = active;
  }, [active]);

  useEffect(() => {
    if (!openMessageId) return;
    void openInboxMessage(openMessageId).finally(() => onMessageOpened?.());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [openMessageId]);

  useEffect(() => {
    const controller = new AbortController();
    apiClient.listInbox(controller.signal)
      .then(items => { setInbox(items); setNeedsReconnect(false); })
      .catch(err => {
        if (controller.signal.aborted) return;
        setInbox([]);
        if (err instanceof GmailReconnectError) setNeedsReconnect(true);
        else setInboxError(err instanceof Error ? err.message : "Could not load the inbox.");
      });
    return () => controller.abort();
  }, [inboxVersion]);

  async function openInboxMessage(id: string) {
    setInboxError(null);
    try {
      const message = await apiClient.getInboxMessage(id);
      reset();
      messageId.current = message.id;
      receivedAt.current = message.received_at;
      sender.current = message.sender;
      subject.current = message.subject;
      setSelectedId(message.id);
      setPasting(false);
      setBody(message.body);
      void analyze(message.body, message.id, "email", message.received_at, message.sender, message.subject);
    } catch (err) {
      if (err instanceof GmailReconnectError) setNeedsReconnect(true);
      setInboxError(err instanceof Error ? err.message : "Could not open that message.");
    }
  }

  function startNew() {
    reset();
    setSelectedId(null);
    setInboxError(null);
    messageId.current = undefined;
    receivedAt.current = undefined;
    sender.current = subject.current = undefined;
    setBody("");
    setPasting(true);
  }

  function editCopy() {
    // The opened message stays as it was. What continues is a pasted copy of its text.
    reset();
    setSelectedId(null);
    messageId.current = undefined;
    receivedAt.current = undefined;
    sender.current = subject.current = undefined;
    setPasting(true);
  }

  function edit(text: string) {
    reset();
    setSelectedId(null);
    if (!text.trim()) messageId.current = undefined;
    receivedAt.current = undefined;  // edited text is no longer the message that arrived
    sender.current = subject.current = undefined;
    setPasting(true);
    setBody(text);
  }

  function submit() {
    void analyze(body, messageId.current, messageId.current && receivedAt.current ? "email" : undefined, receivedAt.current,
      sender.current, subject.current);
    if (window.matchMedia("(max-width: 739px)").matches) {
      results.current?.scrollIntoView({ block: "start" });
    }
  }

  const current = selectedId ? inbox.find(item => item.id === selectedId) : undefined;
  return (
    <>
      <h1 className="sr-only">Inbox</h1>
      {needsReconnect && (
        <p role="alert" className="mb-4 text-sm text-red-700">
          Gmail access has expired, so sample messages are shown. Reconnect Gmail in Settings.
        </p>
      )}
      <div className="mail-layout">
        <InboxList items={inbox} label={inboxLabel} selectedId={selectedId} disabled={saving}
          onSelect={id => void openInboxMessage(id)} addedCounts={addedCounts} />

        <div className="mail-main">
          {!showEditor ? (
            <section className="panel" aria-label="Select an email">
              <div className="empty select-prompt">
                <MousePointerClick />
                <h3>Select an email to review</h3>
                <p>Choose a message from the list on the left. Nexora will suggest tasks from it, and you decide which to keep.</p>
                <Button variant="secondary" size="md" icon={<SquarePen />} disabled={saving} onClick={startNew}>Paste an email instead</Button>
              </div>
            </section>
          ) : (<>
          <section className="panel flex flex-col" aria-label="Open email">
            <div className="panel-heading">
              <h2 className="heading min-w-0"><span className="tile"><Mail /></span>
                <span className="truncate">{current ? current.subject : "Pasted email"}</span>
              </h2>
              {!pasting && (
                <div className="flex items-center gap-2 shrink-0">
                  <Button variant="ghost" size="sm" icon={<Pencil />} disabled={saving} onClick={editCopy}>Edit a copy</Button>
                  <Button variant="quiet" size="sm" icon={<SquarePen />} disabled={saving} onClick={startNew}>Paste email</Button>
                </div>
              )}
            </div>
            {current && <p className="mail-meta">From {senderName(current.sender)}, {formatReceived(current.received_at)}</p>}
            {inboxError && <p role="alert" className="text-red-700 text-sm mb-3">{inboxError}</p>}
            <div className="editor">
              {selectedId ? <MailReader body={body} /> : (
                <textarea
                  ref={editor} aria-label="Email content" value={body}
                  aria-invalid={tooLong} aria-describedby="body-length"
                  disabled={saving} spellCheck={false} placeholder="Paste your email here…"
                  onChange={event => edit(event.target.value)}
                  onPaste={event => {
                    const target = event.currentTarget;
                    if ((target.selectionStart === 0 && target.selectionEnd === body.length)) {
                      messageId.current = crypto.randomUUID();
                      event.preventDefault();
                      edit(event.clipboardData.getData("text/plain"));
                    }
                  }}
                  onKeyDown={event => {
                    if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !tooLong && body.trim() && !loading) {
                      event.preventDefault();
                      submit();
                    }
                  }}
                />
              )}
              <div className="flex justify-between items-center text-[13px] text-muted">
                <span id="body-length" className={tooLong ? "text-red-700" : ""}>
                  {count.toLocaleString("en-US")} {tooLong ? "/ 20,000 characters" : "characters"}
                </span>
                {!selectedId && (
                  <Button variant="ghost" size="sm" className="ml-auto" disabled={!body || saving} icon={<Trash2 />}
                    onClick={() => { edit(""); editor.current?.focus(); }}>Clear</Button>
                )}
              </div>
            </div>
            {/* On a phone the results sit below the email, so point at them. */}
            {(loading || review) && (
              <button type="button" className="jump-results" onClick={() => results.current?.scrollIntoView({ block: "start" })}>
                <ChevronDown size={16} />
                {loading ? "Analyzing…" : review && review.suggestions.length > 0
                  ? `${review.suggestions.length} suggested ${review.suggestions.length === 1 ? "task" : "tasks"}`
                  : "No tasks found"}
              </button>
            )}
            {/* An opened inbox message is analyzed as soon as it opens. Editing it turns it into pasted text. */}
            {!selectedId && (
              <Button variant="primary" size="lg" block loading={loading} icon={<Sparkles />}
                disabled={tooLong || saving || !body.trim()} onClick={submit}>
                {loading ? "Analyzing…" : "Analyze email"}
              </Button>
            )}
          </section>

          <section ref={results} className="panel flex flex-col scroll-mt-20" aria-live="polite" aria-busy={loading}>
            {review?.suggestions.length === 100 &&
              <p className="mb-3 text-sm text-muted">Review is limited to 100 requests. Check longer emails in sections.</p>}
            {error && review && <p role="alert" className="text-red-700 mb-3 text-sm">{error}</p>}
            {review?.summary && (
              <div className="summary-card">
                <h2><Sparkles size={15} /> Summary</h2>
                <p>{review.summary}</p>
              </div>
            )}
            {review?.event && <EventPreviewCard event={review.event} />}
            {review?.date_changes?.map(change => <DateChangeCard key={change.suggestion_id} change={change} />)}
            {review && review.suggestions.length > 0 ? (
              <SuggestionList suggestions={review.suggestions} rejectedIds={review.rejected_ids} onViewTasks={onViewTasks}
                reviewing={loading} saving={saving} setSaving={setSaving} />
            ) : (
              <>
                <h2 className="panel-heading heading"><span className="tile"><ListChecks /></span>Suggested tasks</h2>
                <div className="empty">
                  {loading ? <LoaderCircle className="animate-spin" /> : <ListChecks />}
                  <h3>{error ? "Couldn’t analyze email" : loading ? "Analyzing email…" :
                    review ? (review.date_changes?.length || review.event ? "No new tasks" : "No requests found") : "Ready for your email"}</h3>
                  <p>{error ?? (loading ? "Looking for requests and deadlines." : review ?
                    (selectedId
                      ? "This message does not ask you to do anything, so there is nothing to suggest."
                      : "This email has no direct request, so there is nothing to suggest. Try one that asks for something, such as “Please send the report by Friday.”") :
                    "Open a message on the left, or paste an email and choose Analyze email.")}</p>
                </div>
              </>
            )}
          </section>
          </>)}
        </div>
      </div>
      <p className="flex items-center justify-center gap-2 mt-6 text-[13px] text-muted">
        <LockKeyhole size={14} className="shrink-0"/>
        {review?.method === "gemini"
          ? "This email was sent to Gemini with your permission. You can turn that off in Settings."
          : review?.fallback_reason === "provider_failed"
            ? "Gemini could not be used, so this email was reviewed locally."
            : review?.fallback_reason === "consent_required"
              ? "Gemini is off, so this email was reviewed locally. Turn on external AI in Settings to use it."
            : "Your email is processed locally. Added tasks include their source sentences."}
      </p>
    </>
  );
}
