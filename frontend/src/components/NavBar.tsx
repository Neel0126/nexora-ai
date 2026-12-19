import { CalendarDays, CircleHelp, LogOut, Mail, Settings, SquareCheckBig, Sun, X } from "lucide-react";
import type { ReactNode } from "react";
import { APP_ROUTES, type AppRoute } from "../routes";
import { Button, IconButton } from "./ui";

const ICONS: Record<AppRoute, ReactNode> = {
  review: <Mail />, schedule: <Sun />, month: <CalendarDays />, today: <SquareCheckBig />, settings: <Settings />,
};

function initial(text?: string) {
  return (text?.trim()[0] ?? "?").toUpperCase();
}

export function NavBar({ route, onNavigate, openTasks, account, localMode, onSignOut }: {
  route: AppRoute;
  onNavigate: (route: AppRoute) => void;
  openTasks: number;
  /** The signed-in person's email or name. */
  account?: string;
  localMode: boolean;
  onSignOut: () => void;
}) {
  return (
    <header className="site-header">
      <div className="container-width topbar">
        <div className="brand">
          <img src="/nexora.svg" width="30" height="30" alt="" />
          Nexora
        </div>

        <nav className="main-nav" aria-label="Workspace">
          {APP_ROUTES.map(({ id, label }) => (
            <button key={id} type="button" className="nav-link" aria-current={route === id ? "page" : undefined}
              onClick={() => onNavigate(id)}>
              {ICONS[id]}
              <span>{label}</span>
              {id === "today" && openTasks > 0 && <span className="count" aria-label={openTasks + " open"}>{openTasks}</span>}
            </button>
          ))}
        </nav>

        <div className="top-actions">
          <IconButton label="Help" popoverTarget="help"><CircleHelp size={20} /></IconButton>
          <button type="button" className="avatar" popoverTarget="account" aria-label="Account menu">{initial(account)}</button>
        </div>

        <div popover="auto" id="account" className="popover-box menu">
          <p className="menu-label">{localMode ? "Local mode" : "Signed in as"}</p>
          {!localMode && <p className="menu-value">{account}</p>}
          {!localMode && (
            <Button variant="quiet" size="sm" block icon={<LogOut size={15} />} onClick={onSignOut}>Sign out</Button>
          )}
        </div>

        <div popover="auto" id="help" className="popover-box">
          <div className="heading mb-3">How to review an email
            <IconButton label="Close help" popoverTarget="help" className="ml-auto"><X size={18} /></IconButton>
          </div>
          Paste an English email and choose Analyze email. Expand a suggestion to see its source.
          Check the tasks you want and add them to My tasks.
          <p className="mt-3">The daily briefing shows your calendar, free time and what is due. Local rules can miss requests and dates, so check each deadline. Added tasks include their source sentences and are saved to your account when MongoDB is on.</p>
        </div>
      </div>
    </header>
  );
}

