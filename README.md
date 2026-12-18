# Nexora AI

Paste an English email, select **Analyze email**, then review the suggested tasks and deadlines. Expand any suggestion to check its original sentence. Choose which items to add to **My tasks** and mark them complete there.

Week 1 runs locally with React, TypeScript, Tailwind CSS and FastAPI. It uses English extraction rules and requires no email account, database server or AI key. Use sample data. The local server has one shared user, and restarting it clears saved tasks and their source sentences.

[Architecture and wireframe](docs/architecture.md) · [API contract](docs/api.md) · [Database schema](docs/database.md) · [Sample emails](frontend/src/examples.json)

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
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

On macOS or Linux, use these commands instead.

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m uvicorn app.main:app --reload
```

Visit `http://127.0.0.1:8000/docs` and test `POST /api/v1/emails/review` (or `POST /api/email/review` for backward compatibility).

## Frontend Quickstart

From the repository root, open a second terminal with Node.js 22.12 or newer.

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [Nexora](http://127.0.0.1:5173). Vite proxies `/api` and `/health` requests to port 8000. Use `npm run build` to type-check and build the frontend. If PowerShell blocks npm scripts, use `npm.cmd` in place of `npm`.

## Check the flow

1. The launch example should show three suggestions. Switch to **Office update** to see an empty result.
2. Paste `Please send the slides by Thursday. Can you confirm attendance?` over the sample. Choose **Analyze email** or press Ctrl+Enter.
3. Expect two suggestions. The first has a Thursday deadline and the second has no deadline.
4. Uncheck the second item, add the first and open **My tasks**. Only the selected item should appear on a fresh server.

## First Release Backlog

| Milestone | Platform developer | AI developer | Acceptance check |
|---|---|---|---|
| Email review | Add Google OAuth with Gmail read-only access | Compare Gemini structured output against local rules using sample messages | Each proposed task links back to its source. Informational mail produces no task |
| Task list | Save confirmed tasks in MongoDB by signed-in user | Flag missing or unclear deadlines for review | Rejecting creates nothing. Confirming twice saves one task. A second user cannot access it |
| Today view | Add read-only Google Calendar and display local dates | Combine upcoming events and confirmed tasks into an on-demand briefing | Display the correct local day, including empty schedules. Show an error if sync fails |

Before using personal data, protect OAuth tokens, restrict access per user, support disconnect and deletion, and explain any external AI processing. Treat all email content as untrusted data. Keep send and calendar write permissions disabled.

## Later

Add editable drafts and scheduling with approvals, then meeting transcription, searchable memory, conversational agents and automated workflows.
