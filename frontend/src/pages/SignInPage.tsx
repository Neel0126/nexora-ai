import { Check, LoaderCircle, LogIn, X } from "lucide-react";
import { LandingDemo } from "../components/LandingDemo";
import { ButtonLink, Button } from "../components/ui";
import { useAuth } from "../store/authStore";

const DOES = [
  "Reads your mail and calendar with read-only access.",
  "Suggests tasks and deadlines, and shows the sentence each came from.",
  "Keeps only the tasks you approve.",
  "Puts a task on Google Calendar only if you allow it and press the button.",
  "Lets you disconnect Gmail or Calendar, or delete everything, in Settings.",
];

const NEVER = [
  "Send, change or delete your mail.",
  "Touch your own calendar events. Task events go to a separate Nexora tasks calendar.",
  "Send an email to an AI service unless you turn that on.",
  "Follow instructions that are written inside an email.",
];

const STEPS = [
  ["Bring an email", "Paste one, or open a message from your connected Gmail inbox."],
  ["Check the suggestions", "Every task shows its source sentence and any deadline. Edit it or reject it."],
  ["Keep what you approve", "Approved tasks appear on your Calendar, and Daily briefing shows them beside your day."],
] as const;

export function SignInPage() {
  const { phase, status, error, signInDev, retry } = useAuth();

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
            Google will list what Nexora asks to use: read-only Gmail and read-only Calendar. Test build: only approved test accounts can sign in. If Google says “Access blocked”, ask the developer to add your account as a test user.
          </p>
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
      <header className="container-width flex items-center justify-between h-[72px]">
        <div className="flex items-center gap-2.5 text-[24px] font-medium tracking-tight font-serif">
          <img src="/nexora.svg" width="30" height="30" alt="" /> Nexora
        </div>
        {phase === "signed-out" && status?.mode === "google" && (
          <ButtonLink variant="quiet" size="sm" href="/api/v1/auth/google/login">Sign in</ButtonLink>
        )}
      </header>

      <main className="container-width">
        <section className="landing-hero" aria-labelledby="hero-title">
          <div>
            <h1 id="hero-title">Turn email into tasks you approve.</h1>
            <p className="lede">
              Nexora reads an email, suggests the tasks and deadlines in it, and shows the sentence each one came from.
              Nothing is added until you say so.
            </p>
          </div>
          {action}
        </section>

        <LandingDemo />

        <section className="landing-section" aria-labelledby="how-title">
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

        <section className="landing-section" aria-labelledby="privacy-title">
          <h2 id="privacy-title" className="display text-[30px]">You stay in control of your mail.</h2>
          <p className="text-muted mt-3 max-w-[56ch] leading-relaxed">
            This is an early test build. Use test accounts and synthetic email while the team checks it.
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
      </main>

      <footer className="border-t border-line">
        <div className="container-width py-7 text-[13px] text-muted flex flex-wrap gap-x-6 gap-y-1 justify-between">
          <span>Nexora is a test build. Suggestions can be wrong, so check every task before you keep it.</span>
          <a href="#start" className="hover:text-accent">Back to top</a>
        </div>
      </footer>
    </div>
  );
}
