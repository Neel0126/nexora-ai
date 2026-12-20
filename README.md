# Nexora AI

Turn email into tasks you approve. Nexora reads an email, suggests the tasks and deadlines in it, and shows the sentence each one came from. Nothing is saved until you say so. Approved tasks appear on a calendar and in a daily briefing.

It is an early test build: use test accounts and sample mail, and check every suggestion before you keep it.

## What it does

| Page | What you do there |
| --- | --- |
| **Daily briefing** (opens first) | See today's Google Calendar events and your planned tasks in one list, with what is overdue or due called out first. An optional Gemini-written summary sits at the top once you allow it. **Plan my day** lays the day out in time and says how much does not fit |
| **Inbox** | Open a message from your Gmail inbox (sample messages for test users) or paste an email. Each suggested task shows its source sentence. Edit, change its category and urgency, reject (saved, with Undo) or add it. Meetings and changed dates in an email are shown as previews |
| **Calendar** | A month grid and a list of your tasks, with Google Calendar events shown beside them as read-only items. Give a task a time, and optionally add it to a separate **Nexora tasks** calendar |
| **Settings** | Your account, Gmail and Calendar connections, the two Gemini switches (email review and the daily summary), an **Activity history**, and **Delete my data** |

Sign-in is with Google. Test users can also sign in with synthetic accounts that need no Google at all.

## Safety rules

- **Read-only mail and calendar.** Gmail and Google Calendar are read with read-only access. Email sending is disabled and your own calendar events are never changed.
- **Adding events is separate and off by default.** If you allow it in Settings, task events go to a separate Nexora tasks calendar and nothing else. See [scheduling](docs/scheduling.md).
- **AI is optional and off by default.** Reviews and summaries use local rules on the server. Gemini is used only when you turn on its switch, and each switch says exactly what is sent. See [Settings](docs/settings.md) and [Daily briefing](docs/daily-briefing.md). The Weeks 1 to 4 additions are in [week-1-4-completion.md](docs/week-1-4-completion.md).
- **Email is untrusted text.** Instructions written inside an email are never followed, and text aimed at software is never quoted back as a summary.
- **You control your data.** Disconnect Gmail or Calendar, or delete everything (tasks, connections, the Nexora tasks calendar, and access at Google) from Settings. Email text is never stored, only the tasks you add.
- **Secrets stay out of git.** `backend/.env.local` is git-ignored, and `bash check.sh` fails if an env file is ever tracked.

## Quick start

You need Python 3.12 or newer and Node.js 22.12 or newer. From the repository root:

```bash
bash run.sh
```

This sets up both halves on first run, starts the API on port 8000 and the web app on port 5173, and prints the address. Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Press Ctrl+C to stop both. If a port is already in use, it tells you and stops.

By default `run.sh` uses `AUTH_MODE=dev`, so you pick a synthetic test user (`test1@nexora.test`) and see sample mail and sample calendar events. No Google account, database or AI key is needed. Tasks live in memory and are lost when the server stops.

To use real Google sign-in, MongoDB or Gemini, put the settings in `backend/.env.local` (see [Configuration](#configuration)). `run.sh` loads it automatically.

## Try the flow

1. Sign in as `test1@nexora.test`. **Daily briefing** opens first with sample events.
2. Open **Inbox**, choose **Project review on Friday** and read the summary and the two suggested tasks. Open a task's source to see its sentence.
3. Reject one, add the other, then open **Calendar**. The task is there, and the nav shows an open-task count.
4. On a task, choose **Set a time**, then go back to **Daily briefing** to see it in your day.
5. Back in Inbox, choose **Paste an email instead** and paste `Please send the slides by Thursday. Can you confirm attendance?`. Expect two suggestions: the first with a Thursday deadline, the second with none.

## Configuration

FastAPI reads settings from the process environment at startup. [`backend/.env.example`](backend/.env.example) lists every setting. `run.sh` loads `backend/.env.local` for you. For a manual start, export the variables in your shell.

| Setting | Purpose |
| --- | --- |
| `AUTH_MODE` | `local` (one shared loopback user), `dev` (synthetic test users, the `run.sh` default) or `google` (real sign-in, needs the Google settings) |
| `ALLOWED_TEST_USERS` | Comma-separated Google accounts allowed to sign in, required in `google` mode |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | Google OAuth. Sign-in asks for read-only Gmail and read-only Calendar. Adding events asks for `calendar.app.created` separately, and that scope must be on your Google consent screen first |
| `TOKEN_ENCRYPTION_KEY` | Encrypts Google refresh tokens. Required outside development |
| `MONGODB_URI`, `MONGODB_DB` | Save tasks and sessions in MongoDB. Empty keeps them in memory |
| `REVIEW_PROVIDER`, `GEMINI_API_KEY`, `GEMINI_MODEL` | `REVIEW_PROVIDER=gemini` plus a key makes the Gemini switches in Settings available. Without them everything stays local |

Never commit keys. Use a throwaway database for tests, and a separate `MONGODB_DB` from any other project.

## Manual start

Use this instead of `run.sh` if you want the two servers in separate terminals.

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
AUTH_MODE=dev .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --no-proxy-headers --no-access-log
```

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

On Windows PowerShell, use `.venv\Scripts\python.exe`, set the variable with `$env:AUTH_MODE="dev"`, and use `npm.cmd` if scripts are blocked. Vite proxies `/api` and `/health` to port 8000. If port 8000 is taken, start Uvicorn with `--port 8001` and set `NEXORA_API_PORT=8001` before starting Vite. The interactive API docs are at `http://127.0.0.1:8000/docs` in development only.

Use one worker bound to 127.0.0.1, and do not expose the development proxy to other machines.

## Checks and tests

```bash
bash check.sh
```

This runs the backend tests, the frontend tests, the TypeScript check, the production build, and the "no env file in git" check. MongoDB tests are skipped when MongoDB is not running. To run the parts yourself:

```bash
cd backend && .venv/bin/python -W ignore -m unittest
cd frontend && npm test && npx tsc --noEmit && npm run build
```

- [16 labelled regression emails](backend/tests/emails.json) and the evaluation tools in `backend/eval` (`python -m eval.compare --split dev` for the baseline). The final holdout set was already run once and must not be tuned on.
- `bash smoke.sh https://your-address` checks a running copy from the outside. It signs in nowhere and changes nothing.
- Not tested yet: real Google sign-in and calendar writes, real Gemini answers, and the Docker build. Do those by hand with your own test accounts.

## Project structure

- `frontend/` — React, TypeScript, Tailwind and Vite (`src/pages`, `components`, `services`, `hooks`, `store`, `routes`, `types`)
- `backend/` — FastAPI (`app/api/v1`, `core`, `models`, `schemas`, `repositories`, `services`, `ai`, `integrations`, `database`, `utils`, `tests`, `eval`)
- `docs/` — design notes, the API contract and deployment guides
- `run.sh`, `check.sh`, `smoke.sh`, `Dockerfile`, `docker-compose.yml` — start, verify and package the app

## Documentation

- Product pages: [Daily briefing](docs/daily-briefing.md) · [Settings](docs/settings.md) · [Scheduling and Google Calendar](docs/scheduling.md)
- Design: [Architecture and wireframe](docs/architecture.md) · [API contract](docs/api.md) · [Database and task storage](docs/database.md) · [Sample emails](frontend/src/examples.json)
- Build notes: [Week 1 audit](docs/week-1-audit.md) · [Week 2](docs/week-2.md) · [Week 3](docs/week-3.md) · [Week 5](docs/week-5.md) · [Week 6](docs/week-6.md) · [Week 7](docs/week-7.md) · [Week 8](docs/week-8.md) · [Feature freeze](docs/feature-freeze.md)
- Running it for others: [Private pilot deployment](docs/week-9.md) · [Tester guide](docs/pilot-guide.md)

## Deployment

A private pilot runs as one container with its own MongoDB: copy `backend/env.production.template` to `backend/.env.production`, fill it in, and run `docker compose up --build`. In production the server refuses to start unless sign-in, https addresses, allowed hosts, MongoDB and a token key are all set. Full steps and rules are in [docs/week-9.md](docs/week-9.md).

## Not built yet

Editable drafts, sending email, changing your own calendar events, meeting transcription, searchable memory, conversational agents and automated workflows. Scheduling is deliberately limited to the separate Nexora tasks calendar.
