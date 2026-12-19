# Nexora AI

Paste an English email, select **Analyze email**, then review the suggested tasks and deadlines. Expand any suggestion to check its original sentence. Choose which items to add to your tasks, then see and complete them on the **Calendar** page.

Week 1 runs locally with React, TypeScript, Tailwind CSS and FastAPI. It uses English extraction rules and requires no email account, database server or AI key. Use sample data. The local server has one shared user, and restarting it clears saved tasks and their source sentences.

[Week 1 audit](docs/week-1-audit.md) · [Week 2 notes](docs/week-2.md) · [Week 3 notes](docs/week-3.md) · [Week 5 notes](docs/week-5.md) · [Week 6 notes](docs/week-6.md) · [Week 7 notes](docs/week-7.md) · [Week 8 notes](docs/week-8.md) · [Feature freeze](docs/feature-freeze.md) · [Architecture and wireframe](docs/architecture.md) · [API contract](docs/api.md) · [Database and task storage](docs/database.md) · [Sample emails](frontend/src/examples.json)

## Project Structure

- `frontend/` — React + TypeScript + Vite client (`src/components`, `pages`, `services`, `hooks`, `store`, `types`, `routes`, `App.tsx`)
- `backend/` — FastAPI backend (`app/api/v1`, `core`, `models`, `schemas`, `repositories`, `services`, `ai`, `integrations`, `database`, `utils`, `tests`)
- `docs/` — Architecture and design notes

## Backend Quickstart

From the repository root, use Python 3.12 or newer in the first terminal.

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m unittest -v
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --no-proxy-headers --no-access-log
```

On macOS or Linux, use these commands instead.

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --no-proxy-headers --no-access-log
```

Visit `http://127.0.0.1:8000/docs` and test `POST /api/v1/emails/review` (or `POST /api/email/review` for backward compatibility).

## Frontend Quickstart

From the repository root, open a second terminal with Node.js 22.12 or newer.

```powershell
cd frontend
npm ci
npm test
npm run build
npm run dev -- --host 127.0.0.1
```

Open [Nexora](http://127.0.0.1:5173). Vite proxies `/api` and `/health` requests to port 8000. Use `npm run build` to type-check and build the frontend. If PowerShell blocks npm scripts, use `npm.cmd` in place of `npm`.

## Sign-in (Week 2)

By default in development the API shares one loopback user, as in Week 1. To try sign-in with synthetic test users, start the backend with `AUTH_MODE=dev` and choose `test1@nexora.test` in the app. Google sign-in and the Gemini comparison are described in [Week 2 notes](docs/week-2.md). Run `python -m eval.compare` in `backend` for the labelled-email baseline.

## Check the flow

1. The launch example should show three suggestions. Switch to **Office update** to see an empty result.
2. Paste `Please send the slides by Thursday. Can you confirm attendance?` over the sample. Choose **Analyze email** or press Ctrl+Enter.
3. Expect two suggestions. The first has a Thursday deadline and the second has no deadline.
4. Uncheck the second item, add the first and open **Calendar** (the List view shows it). Only the selected item should appear on a fresh server.

## Local safety and testing

Use the same checkout for frontend and backend. The backend tests also read the dashboard examples. The frontend tests use Node's built-in runner and TypeScript stripping. Close the running Vite server before `npm ci` on Windows if a native file is locked.

FastAPI reads process variables on startup. `backend/.env.example` is a reference file. No dotenv loader is installed. `ENVIRONMENT` defaults to `development`. Only local development has a shared identity. Other environments reject API requests until authentication is implemented. Use a single worker bound to 127.0.0.1. Do not expose the development proxy to other machines.

If port 8000 already holds a session you need to keep, append `--port 8001` to the Uvicorn command and set `$env:NEXORA_API_PORT="8001"` before starting Vite in PowerShell. Each API process has independent tasks. Reloading or stopping an API process loses its tasks.

Try the [16 labelled regression emails](backend/tests/emails.json). In the internship example, confirmation is due Wednesday at 5 PM. Preparing the demo has no specified deadline. Both actions keep the original sentence and can be saved independently. Review never creates a calendar event.

## First Release Backlog

| Milestone | Platform developer | AI developer | Acceptance check |
|---|---|---|---|
| Email review | Add Google OAuth with Gmail read-only access | Compare Gemini structured output against local rules using sample messages | Each proposed task links back to its source. Informational mail produces no task |
| Task list | Save confirmed tasks in MongoDB by signed-in user | Flag missing or unclear deadlines for review | Rejecting creates nothing. Confirming twice saves one task. A second user cannot access it |
| Today view | Add read-only Google Calendar and display local dates | Combine upcoming events and confirmed tasks into an on-demand briefing | Display the correct local day, including empty schedules. Show an error if sync fails |

Before using personal data, protect OAuth tokens, restrict access per user, support disconnect and deletion, and explain any external AI processing. Treat all email content as untrusted data. Keep email sending disabled. Calendar writing is off until a person allows it, and then limited to a separate Nexora tasks calendar (see [scheduling](docs/scheduling.md)).

## Later

Add editable drafts and scheduling with approvals, then meeting transcription, searchable memory, conversational agents and automated workflows.

- Private pilot deployment: [docs/week-9.md](docs/week-9.md), tester notes: [docs/pilot-guide.md](docs/pilot-guide.md)
