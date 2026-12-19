import { LoaderCircle, LogIn, ShieldCheck } from "lucide-react";
import { useAuth } from "../store/authStore";

export function SignInPage() {
  const { phase, status, error, signInDev, retry } = useAuth();
  return (
    <main className="container-width">
      <section className="panel mx-auto mt-16 max-w-md flex flex-col gap-4 text-center items-center" aria-labelledby="signin-title">
        <img src="/nexora.svg" width="44" height="44" alt="" />
        <h1 id="signin-title">Sign in to Nexora</h1>
        {phase === "loading" && <p className="text-muted flex items-center gap-2"><LoaderCircle className="animate-spin" size={18} /> Checking your session…</p>}
        {error && <p role="alert" className="text-red-700 text-sm">{error}</p>}
        {phase === "error" && <button className="primary w-full" onClick={retry}>Try again</button>}
        {phase === "signed-out" && status?.mode === "google" && (
          <>
            <a className="primary w-full" href="/api/v1/auth/google/login"><LogIn size={18} /> Continue with Google</a>
            <p className="text-[13px] text-muted">This is a test build. Only approved test accounts can sign in. If Google says "Access blocked", ask the developer to add your account as a test user.</p>
            <p className="text-[13px] text-muted">Nexora only asks for your name and email now. It does not read email until you connect Gmail, and it never sends mail.</p>
          </>
        )}
        {phase === "signed-out" && status?.mode === "dev" && (
          <>
            <p className="text-sm text-muted">Development build. Pick a synthetic test user.</p>
            {status.dev_test_users.map(email => (
              <button key={email} className="primary w-full px-4" onClick={() => void signInDev(email)}>{email}</button>
            ))}
          </>
        )}
        <p className="flex items-center gap-2 text-[13px] text-muted"><ShieldCheck size={14} className="shrink-0" /> Test accounts and synthetic email only.</p>
      </section>
    </main>
  );
}
