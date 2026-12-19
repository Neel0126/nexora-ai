import { useState } from "react";
import { CalendarDays, Mail, Settings, SquareCheckBig, CircleHelp, LogOut, X } from "lucide-react";
import { EmailReviewPage } from "./pages/EmailReviewPage";
import { SettingsPage } from "./pages/SettingsPage";
import { TodayBriefingPage } from "./pages/TodayBriefingPage";
import { TodayPage } from "./pages/TodayPage";
import { APP_ROUTES, type AppRoute } from "./routes";
import { SignInPage } from "./pages/SignInPage";
import { AppStoreProvider, useAppStore } from "./store/appStore";
import { AuthProvider, useAuth } from "./store/authStore";

function AppShell() {
  const [route, setRoute] = useState<AppRoute>("review");
  const [openMessage, setOpenMessage] = useState<string | null>(null);
  const { tasks } = useAppStore();
  const { user, status, signOut } = useAuth();
  const openTasks = tasks.filter(t => !t.completed).length;
  return (
    <>
      <header className="bg-card border-b border-line">
        <div className="container-width topbar">
          <div className="flex items-center gap-2.5 text-[24px] font-medium tracking-tight font-serif">
            <img src="/nexora.svg" width="30" height="30" alt="" />
            Nexora
          </div>
          <nav className="flex h-full gap-7" aria-label="Workspace">
            {APP_ROUTES.map(({ id, label }) => (
              <button key={id} className="nav-link" aria-current={route === id ? "page" : undefined}
                onClick={() => setRoute(id)}>
                {id === "review" ? <Mail size={18} /> : id === "settings" ? <Settings size={18} /> : id === "schedule" ? <CalendarDays size={18} /> : <SquareCheckBig size={18} />}
                {label}
                {id === "today" && openTasks > 0 && <span className="count">{openTasks}</span>}
              </button>
            ))}
          </nav>
          <div className="flex items-center gap-5 max-[700px]:gap-3 justify-self-end">
            <span className="flex items-center gap-2 text-[13px] font-medium text-muted max-w-[210px] truncate whitespace-nowrap">
              <span className="size-2 rounded-full bg-sage ring-4 ring-[#e6efe8]" />
              <span className="truncate max-[700px]:hidden">{status?.mode === "local" ? "Local mode" : user?.email || user?.name}</span>
            </span>
            {status?.mode !== "local" && (
              <button className="flex items-center gap-1.5 text-[13px] font-medium text-muted hover:text-red-700 whitespace-nowrap"
                onClick={() => void signOut()}><LogOut size={15} /> Sign out</button>
            )}
            <div className="h-5 border-l border-line" />
            <button popoverTarget="help" aria-label="Help" className="icon-button"><CircleHelp size={21} /></button>
            <div popover="auto" id="help" className="popover-box">
              <div className="heading mb-3">How to review an email
                <button popoverTarget="help" aria-label="Close help" className="icon-button ml-auto"><X size={18}/></button>
              </div>
              Paste an English email and choose Analyze email. Expand a suggestion to see its source.
              Check the tasks you want and add them to My tasks.
              <p className="mt-3">Local rules can miss requests and dates. Added tasks include their source sentences and are saved to your account when MongoDB is on. Without it they last until the API restarts.</p>
            </div>
          </div>
        </div>
      </header>
      <main className="container-width">
        <div hidden={route !== "review"}>
          <EmailReviewPage onViewTasks={() => setRoute("today")} openMessageId={openMessage}
            onMessageOpened={() => setOpenMessage(null)} />
        </div>
        {route === "today" && <TodayBriefingPage onReview={() => setRoute("review")}
          onOpenMessage={id => { setOpenMessage(id); setRoute("review"); }} />}
        {route === "schedule" && <TodayPage onSettings={() => setRoute("settings")}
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
