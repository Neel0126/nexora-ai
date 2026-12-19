import { useEffect } from "react";
import { Check, LoaderCircle, LogIn, X } from "lucide-react";
import { LandingDemo } from "../components/LandingDemo";
import { ButtonLink, Button } from "../components/ui";
import { useAuth } from "../store/authStore";

const DOES = [
  "Reads your mail and calendar with read-only access.",
  "Suggests tasks and deadlines, and shows the sentence each came from.",
  "Keeps only the tasks you approve.",
  "Adds a task to a separate Nexora tasks calendar only if you allow it and press the button.",
  "Uses Gemini, Google’s AI service, only if you turn on a switch for email review, for the daily summary, or both.",
  "Lets you disconnect Gmail or Calendar, or delete everything, in Settings.",
];

const NEVER = [
  "Send, change or delete your mail.",
  "Touch your own calendar events.",
  "Send anything to an AI service while those switches are off.",
  "Follow instructions that are written inside an email.",
];

const STEPS = [
  ["Bring an email", "Paste one, or open a message from your connected Gmail inbox."],
  ["Check the suggestions", "Every task shows its source sentence and any deadline. Edit it or reject it."],
  ["Keep what you approve", "Only approved tasks are saved, and you can give them a time on your calendar."],
  ["Start your day with a briefing", "See your events and tasks in one list, with what is overdue or due called out first."],
] as const;

const NAV = [
  ["example", "Example"],
  ["how", "How it works"],
  ["control", "Your control"],
  ["faq", "Questions"],
] as const;

const FAQ = [
  ["id-readonly", "What does read-only mean?", "Nexora can look at your mail and calendar. It cannot send, edit, move or delete anything in them."],
  ["id-ai", "When is an AI service used?", "Only after you turn on a switch in Settings, for email review, the daily summary, or both. With both off, simple local rules do the work and nothing leaves Nexora."],
  ["id-calendar", "Does it change my calendar?", "Not your own events. A task goes onto a separate Nexora tasks calendar only if you allow that and press the button."],
  ["id-delete", "Can I leave and take my data with me?", "Yes. In Settings you can disconnect Gmail or Calendar, or delete everything."],
] as const;

export function SignInPage() {
  const { phase, status, error, signInDev, retry } = useAuth();

  // Opening a link like #id-ai (from the trust section) should open that answer, not only scroll to it.
  useEffect(() => {
    const open = () => {
      const el = document.getElementById(window.location.hash.slice(1));
      if (el instanceof HTMLDetailsElement) el.open = true;
    };
    open();
    window.addEventListener("hashchange", open);
    return () => window.removeEventListener("hashchange", open);
  }, []);

  const action = (
    <div className="start-card" id="start">
      {phase === "loading" && (
        <p className="text-muted flex items-center gap-2"><LoaderCircle className="animate-spin" size={18} /> Checking your session…</p>
      )}
      {error && <p role="alert" className="text-red-700 text-sm max-w-md">{error}</p>}
      {phase === "error" && <Button variant="primary" size="lg" onClick={retry}>Try again</Button>}
      {phase === "signed-out" && status?.mode === "google" && (
        <>
          <ButtonLink variant="primary" size="lg" icon={<LogIn />} href="/api/v1/auth/google/login">Continue with Google</ButtonLink>
          <p className="text-[13px] text-muted max-w-md">
            Read-only access to Gmail and Calendar. This is a test build, so only approved test accounts can sign in.
          </p>
          <details className="text-[13px] text-muted max-w-md">
            <summary className="cursor-pointer hover:text-ink">Google says “Access blocked”?</summary>
            <p className="mt-1.5">Ask the developer to add your Google account as a test user, then try again.</p>
          </details>
        </>
      )}
      {phase === "signed-out" && status?.mode === "dev" && (
        <>
          <p className="text-sm text-muted">Development build. Pick a synthetic test user.</p>
          <div className="flex flex-wrap gap-3">
            {status.dev_test_users.map(email => (
              <Button key={email} variant="primary" size="lg" onClick={() => void signInDev(email)}>{email}</Button>
            ))}
          </div>
        </>
      )}
    </div>
  );

  return (
    <div className="landing">
      <header className="landing-header">
        <div className="container-width flex items-center justify-between gap-4 h-[72px]">
          <a href="#start" className="flex items-center gap-2.5 text-[24px] font-medium tracking-tight font-serif" aria-label="Nexora, back to top">
            <img src="/nexora.svg" width="30" height="30" alt="" /> Nexora
          </a>
          <nav aria-label="On this page" className="landing-nav">
            {NAV.map(([id, label]) => <a key={id} href={"#" + id}>{label}</a>)}
          </nav>
          {phase === "signed-out" && status?.mode === "google" && (
            <ButtonLink variant="quiet" size="sm" href="/api/v1/auth/google/login">Sign in</ButtonLink>
          )}
          {phase === "signed-out" && status?.mode === "dev" && (
            <ButtonLink variant="quiet" size="sm" href="#start">Sign in</ButtonLink>
          )}
        </div>
      </header>

      <main className="container-width">
        <section className="landing-hero" aria-labelledby="hero-title">
          <div>
            <h1 id="hero-title">Turn email into tasks you approve.</h1>
            <p className="lede">
              Nexora reads an email and suggests the tasks and deadlines in it, each with the sentence it came from.
              Nothing is kept until you approve it, and AI stays off until you turn it on.
            </p>
          </div>
          {action}
        </section>

        <LandingDemo />

        <section className="landing-section" id="how" aria-labelledby="how-title">
          <h2 id="how-title" className="display text-[30px] mb-8">How it works</h2>
          <ol className="step-list">
            {STEPS.map(([title, text], i) => (
              <li key={title} className="step">
                <span className="n" aria-hidden="true">{i + 1}</span>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="landing-section" id="control" aria-labelledby="privacy-title">
          <h2 id="privacy-title" className="display text-[30px]">You stay in control.</h2>
          <p className="text-muted mt-3 max-w-[56ch] leading-relaxed">
            Access to your mail and calendar is <a className="btn-text" href="#id-readonly">read-only</a>, and every <a className="btn-text" href="#id-ai">AI feature</a> is off until you switch it on.
          </p>
          <div className="trust">
            <div>
              <h3>Nexora does</h3>
              <ul>{DOES.map(t => <li key={t}><Check size={18} className="yes" /> <span>{t}</span></li>)}</ul>
            </div>
            <div>
              <h3>Nexora never</h3>
              <ul>{NEVER.map(t => <li key={t}><X size={18} className="no" /> <span>{t}</span></li>)}</ul>
            </div>
          </div>
        </section>

        <section className="landing-section" id="faq" aria-labelledby="faq-title">
          <h2 id="faq-title" className="display text-[30px] mb-6">Questions</h2>
          <div className="faq">
            {FAQ.map(([id, q, a]) => (
              <details key={id} id={id}>
                <summary>{q}</summary>
                <p>{a}</p>
              </details>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="container-width py-7 text-[13px] text-muted flex flex-wrap gap-x-6 gap-y-1 justify-between">
          <span>Early test build: use test accounts and sample email. Suggestions can be wrong, so check every task before you keep it.</span>
          <a href="#start" className="hover:text-accent">Back to top</a>
        </div>
      </footer>
    </div>
  );
}
