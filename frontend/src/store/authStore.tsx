import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { apiClient, onUnauthorized } from "../services/api";
import type { AuthStatus, AuthUser } from "../types";

type Phase = "loading" | "signed-out" | "signed-in" | "error";

interface AuthState {
  phase: Phase;
  status: AuthStatus | null;
  user: AuthUser | null;
  error: string | null;
  signInDev: (email: string) => Promise<void>;
  signOut: () => Promise<void>;
  retry: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export const AUTH_ERRORS: Record<string, string> = {
  access_denied: "Google sign-in was cancelled.",
  not_allowed: "This Google account is not on the approved test list.",
  unverified_email: "Google could not verify that email address.",
  invalid_state: "The sign-in expired. Try again.",
  invalid_token: "Google sign-in could not be verified. Try again.",
  token_exchange_failed: "Google sign-in failed. Try again.",
  not_configured: "Google sign-in is not set up on this server yet.",
};

/** Reads and clears ?auth_error= left by the Google callback redirect. */
function takeCallbackError(): string | null {
  const url = new URL(window.location.href);
  const code = url.searchParams.get("auth_error");
  if (!code) return null;
  url.searchParams.delete("auth_error");
  window.history.replaceState(null, "", url.pathname + url.search + url.hash);
  return AUTH_ERRORS[code] ?? "Sign-in failed. Try again.";
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [phase, setPhase] = useState<Phase>("loading");
  const [status, setStatus] = useState<AuthStatus | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const callbackError = takeCallbackError();
    setPhase("loading");
    (async () => {
      try {
        const [nextStatus, nextUser] = await Promise.all([
          apiClient.getAuthStatus(controller.signal), apiClient.getSession(controller.signal),
        ]);
        if (controller.signal.aborted) return;
        setStatus(nextStatus);
        setUser(nextUser);
        setError(callbackError);
        setPhase(nextUser ? "signed-in" : "signed-out");
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err.message : "Cannot reach the API.");
        setPhase("error");
      }
    })();
    return () => controller.abort();
  }, [attempt]);

  useEffect(() => onUnauthorized(() => {
    setUser(null);
    setError("Your session ended. Sign in again.");
    setPhase("signed-out");
  }), []);

  const signInDev = useCallback(async (email: string) => {
    setError(null);
    try {
      setUser(await apiClient.devLogin(email));
      setPhase("signed-in");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    }
  }, []);

  const signOut = useCallback(async () => {
    try {
      await apiClient.logout();
    } catch {
      setError("Could not reach the API to sign out. Your session may still be active.");
      return;
    }
    setUser(null);
    setError(null);
    setPhase("signed-out");
  }, []);

  const retry = useCallback(() => setAttempt(n => n + 1), []);

  return (
    <AuthContext.Provider value={{ phase, status, user, error, signInDev, signOut, retry }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
