import { useCallback, useEffect, useState } from "react";
import { EmailReviewPage } from "./pages/EmailReviewPage";
import { SettingsPage } from "./pages/SettingsPage";
import { CalendarPage } from "./pages/CalendarPage";
import { TodayBriefingPage } from "./pages/TodayBriefingPage";
import { TodayPage } from "./pages/TodayPage";
import { NavBar } from "./components/NavBar";
import { hashForRoute, routeFromHash, type AppRoute } from "./routes";
import { SignInPage } from "./pages/SignInPage";
import { AppStoreProvider, useAppStore } from "./store/appStore";
import { AuthProvider, useAuth } from "./store/authStore";

function AppShell() {
  // The page is kept in the address (#calendar), so a refresh or a bookmark opens the same page and Back works.
  const [route, setRouteState] = useState<AppRoute>(() => routeFromHash(window.location.hash));
  const setRoute = useCallback((next: AppRoute) => {
    setRouteState(next);
    const hash = hashForRoute(next);
    if (window.location.hash !== hash) window.history.pushState(null, "", window.location.pathname + window.location.search + hash);
  }, []);
  useEffect(() => {
    const follow = () => setRouteState(routeFromHash(window.location.hash));
    window.addEventListener("popstate", follow);
    window.addEventListener("hashchange", follow);
    return () => { window.removeEventListener("popstate", follow); window.removeEventListener("hashchange", follow); };
  }, []);
  const [openMessage, setOpenMessage] = useState<string | null>(null);
  const { tasks } = useAppStore();
  const { user, status, signOut } = useAuth();
  const openTasks = tasks.filter(t => !t.completed).length;
  return (
    <>
      <NavBar route={route} onNavigate={setRoute} openTasks={openTasks} account={user?.email || user?.name}
        localMode={status?.mode === "local"} onSignOut={() => void signOut()} />
      <main className="container-width">
        <div hidden={route !== "review"}>
          <EmailReviewPage active={route === "review"} onViewTasks={() => setRoute("today")} openMessageId={openMessage}
            onMessageOpened={() => setOpenMessage(null)} />
        </div>
        {route === "today" && <TodayBriefingPage onReview={() => setRoute("review")}
          onOpenMessage={id => { setOpenMessage(id); setRoute("review"); }} />}
        {route === "schedule" && <TodayPage onSettings={() => setRoute("settings")}
          onOpenMessage={id => { setOpenMessage(id); setRoute("review"); }} />}
        {route === "month" && <CalendarPage onSettings={() => setRoute("settings")}
          onOpenMessage={id => { setOpenMessage(id); setRoute("review"); }} />}
        {route === "settings" && <SettingsPage />}
      </main>
    </>
  );
}

function Gate() {
  const { phase, user } = useAuth();
  if (phase !== "signed-in" || !user) return <SignInPage />;
  // Keyed by user so one account's tasks never linger in memory after switching accounts.
  return <AppStoreProvider key={user.id}><AppShell /></AppStoreProvider>;
}

export function App() {
  return <AuthProvider><Gate /></AuthProvider>;
}

export default App;
