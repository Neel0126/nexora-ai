import { Check, LoaderCircle, LogIn } from "lucide-react";
import { ButtonLink, Button } from "../components/ui";
import { useAuth } from "../store/authStore";

const PROMISES = [
  "Gmail access is read-only. Nexora never sends, changes or deletes your mail.",
  "Your calendar is read-only too. Google shows both permissions when you sign in, and you can untick either one.",
  "Emails are reviewed on the server with simple rules. Nothing goes to an AI service unless you turn that on.",
  "Disconnect Gmail or Calendar, or delete all your data, from Settings at any time.",
];

const STEPS = [
  ["Bring an email", "Paste one, or open a message from your connected Gmail inbox."],
  ["Check the suggestions", "Every task shows the sentence it came from and any deadline. Edit it or reject it."],
  ["Keep what you approve", "Approved tasks go to My tasks, and Today shows them next to your calendar."],
] as const;

export function SignInPage() {
  const { phase, status, error, signInDev, retry } = useAuth();

  const action = (
    <div className="mt-9 flex flex-col items-start gap-3" id="start">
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
            {action}
          </div>

          <figure className="sample" aria-label="Example: a request in an email becomes a suggested task">
            <div className="sample-mail">
              <p className="text-muted text-[13px] mb-3">From Priya · Project handover</p>
              <p>Hi Sam, thanks for the notes yesterday.</p>
              <p className="mt-2">
                <span className="mark">Please send the signed form by Friday 9 AM.</span>{" "}
                I will book the room once it is in.
              </p>
            </div>
            <div className="sample-task">
              <div className="flex items-start gap-3">
                <span className="mt-1 grid place-items-center size-[18px] rounded-[4px] bg-accent text-white"><Check size={13} strokeWidth={3} /></span>
                <div className="min-w-0">
                  <p className="task-title">Send the signed form</p>
                  <span className="deadline dated mt-1.5">by Friday 9 AM</span>
                  <p className="text-[13px] text-muted mt-2.5">Source: “Please send the signed form by Friday 9 AM.”</p>
                </div>
              </div>
            </div>
            <figcaption className="sr-only">Sample email on top, the task Nexora suggests from it below.</figcaption>
          </figure>
        </section>

        <section className="pb-24" aria-labelledby="how-title">
          <h2 id="how-title" className="display text-[30px] mb-8">How it works</h2>
          <ol className="step-list">
            {STEPS.map(([title, text], i) => (
              <li key={title} className="step">
                <span className="n">Step {i + 1}</span>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="pb-24 grid gap-8 min-[900px]:grid-cols-[1fr_1.2fr] min-[900px]:gap-16" aria-labelledby="privacy-title">
          <div>
            <h2 id="privacy-title" className="display text-[30px]">You stay in control of your mail.</h2>
            <p className="text-muted mt-4 max-w-[40ch] leading-relaxed">
              This is an early test build. Use test accounts and synthetic email while the team checks it.
            </p>
          </div>
          <ul className="promise-list">
            {PROMISES.map(text => <li key={text}><Check size={18} /> <span>{text}</span></li>)}
          </ul>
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
