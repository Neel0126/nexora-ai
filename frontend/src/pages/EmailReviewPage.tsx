import { useEffect, useRef, useState } from "react";
import { ChevronDown, FileText, ListChecks, LoaderCircle, LockKeyhole, Mail, Sparkles, Trash2 } from "lucide-react";
import { SuggestionList } from "../components/SuggestionList";
import { useEmailReview } from "../hooks/useEmailReview";
import examples from "../examples.json";
import { GmailPanel } from "../components/GmailPanel";
import { GmailReconnectError, apiClient } from "../services/api";
import { getExternalAiConsent } from "../services/preferences";
import { useAuth } from "../store/authStore";
import type { InboxSummary } from "../types";

export function EmailReviewPage({ onViewTasks, openMessageId, onMessageOpened }: {
  onViewTasks: () => void;
  /** A task's "Open message" link asks for this message to be loaded. */
  openMessageId?: string | null;
  onMessageOpened?: () => void;
}) {
  const { user } = useAuth();
  const [body, setBody] = useState(examples[0].body);
  const [saving, setSaving] = useState(false);
  const messageId = useRef<string | undefined>(undefined);
  const receivedAt = useRef<string | undefined>(undefined);
  const editor = useRef<HTMLTextAreaElement>(null);
  const results = useRef<HTMLElement>(null);
  const { review, loading, error, analyze, reset } = useEmailReview(examples[0].body, () => getExternalAiConsent(user?.id));
  const [inbox, setInbox] = useState<InboxSummary[]>([]);
  const [inboxError, setInboxError] = useState<string | null>(null);
  const [needsReconnect, setNeedsReconnect] = useState(false);
  const [inboxVersion, setInboxVersion] = useState(0);
  const gmailInbox = inbox[0]?.source === "gmail";
  const inboxLabel = gmailInbox ? "Gmail inbox" : "Sample inbox";
  const sample = examples.some(example => example.body === body);
  const count = Array.from(body).length;
  const tooLong = count > 20000;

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
      setBody(message.body);
      void analyze(message.body, message.id, "email", message.received_at);
    } catch (err) {
      if (err instanceof GmailReconnectError) setNeedsReconnect(true);
      setInboxError(err instanceof Error ? err.message : "Could not open that message.");
    }
  }

  function edit(text: string) {
    reset();
    if (!text.trim()) messageId.current = undefined;
    receivedAt.current = undefined;  // edited text is no longer the message that arrived
    setBody(text);
  }

  function submit() {
    void analyze(body, messageId.current, messageId.current && receivedAt.current ? "email" : undefined, receivedAt.current);
    if (window.matchMedia("(max-width: 739px)").matches) {
      results.current?.scrollIntoView({ block: "start" });
    }
  }

  return (
    <>
      <div className="intro">
        <div>
          <h1>Email review</h1>
          <p>Turn requests in your email into actionable tasks.</p>
        </div>
        <img src="/flight.svg" className="hidden sm:block w-[260px] mr-4" alt="" />
      </div>
      <GmailPanel needsReconnect={needsReconnect} onChange={() => { setInboxError(null); setInboxVersion(n => n + 1); }} />
      <div className="grid gap-4 min-[740px]:grid-cols-2 lg:gap-6">
        <section className="panel flex flex-col">
          <div className="panel-heading">
            <h2 className="heading"><span className="tile"><Mail /></span>Email content</h2>
            <label className="examples">
              <FileText size={15} /> Examples <ChevronDown size={14} />
              <select aria-label="Choose an example email" value="" disabled={saving}
                onChange={event => {
                  const text = examples[Number(event.target.value)].body;
                  reset();
                  messageId.current = undefined;
                  receivedAt.current = undefined;
                  setBody(text);
                  void analyze(text);
                }}>
                <option value="" disabled>Choose an example</option>
                {examples.map((item, i) => <option value={i} key={item.name}>{item.name}</option>)}
              </select>
            </label>
            {inbox.length > 0 && (
              <label className="examples">
                <Mail size={15} /> {inboxLabel} <ChevronDown size={14} />
                <select aria-label={"Open a message from the " + inboxLabel.toLowerCase()} value="" disabled={saving}
                  onChange={event => void openInboxMessage(event.target.value)}>
                  <option value="" disabled>Choose a message</option>
                  {inbox.map(item => <option value={item.id} key={item.id}>{item.subject}</option>)}
                </select>
              </label>
            )}
          </div>
          {inboxError && <p role="alert" className="text-red-700 text-sm px-4">{inboxError}</p>}
          <div className="editor">
            <textarea
              ref={editor} aria-label="Email content" value={body}
              aria-invalid={tooLong} aria-describedby="body-length"
              disabled={saving} spellCheck={false} placeholder="Paste your email here…"
              onChange={event => edit(event.target.value)}
              onPaste={event => {
                const target = event.currentTarget;
                if (sample || (target.selectionStart === 0 && target.selectionEnd === body.length)) {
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
            <div className="flex justify-between items-center text-[13px] text-muted">
              <span id="body-length" className={tooLong ? "text-red-700" : ""}>
                {count.toLocaleString("en-US")} {tooLong ? "/ 20,000 characters" : "characters"}
              </span>
              {review?.summary && <button className="link ml-auto mr-4" popoverTarget="summary">Summary</button>}
              <button disabled={!body || saving} className="flex items-center gap-1.5 hover:text-red-600"
                onClick={() => { edit(""); editor.current?.focus(); }}>
                <Trash2 size={14}/> Clear
              </button>
            </div>
          </div>
          <div popover="auto" id="summary" className="popover-box">
            <h2 className="heading mb-2">Email summary</h2>
            <p className="break-words">{review?.summary}</p>
            <button popoverTarget="summary" className="link mt-4">Close</button>
          </div>
          <button className="primary" disabled={loading || tooLong || saving || !body.trim()} onClick={submit}>
            {loading ? <LoaderCircle className="animate-spin" /> : <Sparkles />}
            {loading ? "Analyzing…" : "Analyze email"}
          </button>
        </section>
        <section ref={results} className="panel flex flex-col scroll-mt-4" aria-live="polite" aria-busy={loading}>
          {review?.suggestions.length === 100 &&
            <p className="mb-3 text-sm text-muted">Review is limited to 100 requests. Check longer emails in sections.</p>}
          {error && review && <p role="alert" className="text-red-700 mb-3 text-sm">{error}</p>}
          {review && review.suggestions.length > 0 ? (
            <SuggestionList suggestions={review.suggestions} onViewTasks={onViewTasks}
              reviewing={loading} saving={saving} setSaving={setSaving} />
          ) : (
            <>
              <h2 className="panel-heading heading"><span className="tile"><ListChecks /></span>Suggested tasks</h2>
              <div className="empty">
                {loading ? <LoaderCircle className="animate-spin" /> : <ListChecks />}
                <h3>{error ? "Couldn’t analyze email" : loading ? "Analyzing email…" :
                  review ? "No requests found" : "Ready for your email"}</h3>
                <p>{error ?? (loading ? "Looking for requests and deadlines." : review ?
                  "Try an email with a direct request, such as “Please send the report by Friday.”" :
                  "Paste an email and choose Analyze email to see suggested tasks here.")}</p>
              </div>
            </>
          )}
        </section>
      </div>
      <p className="flex items-center justify-center gap-2 mt-6 text-[13px] text-muted">
        <LockKeyhole size={14} className="shrink-0"/>
        {review?.method === "gemini"
          ? "This email was sent to Gemini with your permission. You can turn that off in Settings."
          : review?.fallback_reason === "provider_failed"
            ? "Gemini could not be used, so this email was reviewed locally."
            : "Your email is processed locally. Added tasks include their source sentences."}
      </p>
    </>
  );
}
