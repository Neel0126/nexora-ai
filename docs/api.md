# HTTP contract

Use JSON and the prefix `/api/v1`. FastAPI generates [interactive documentation](http://127.0.0.1:8000/docs) and [OpenAPI](http://127.0.0.1:8000/openapi.json) from the Pydantic schemas. The frontend mirrors response fields in `src/types/index.ts`.

## POST /api/v1/emails/review

The required `body` is a string of 1–20,000 characters after trimming whitespace. Optional `source_type` is `paste` (default) or `email`. Optional `source_message_id` gives the message a stable identity across retries. Omit it to use a content digest. IDs have 1–160 ASCII letters, digits or characters from `._:@+-`. Unknown request fields are rejected. The server determines the user independently.

```json
{"body":"Please send the slides by Thursday. Can you confirm attendance?","source_message_id":"paste-42","received_at":"2026-12-16T10:00:00+05:30","time_zone":"Asia/Kolkata"}
```

A successful review returns HTTP 200 and `Cache-Control: no-store`.

```json
{
  "summary": "Asks you to: Send the slides (by Thursday); Confirm attendance.",
  "suggestions": [
    {
      "title": "Send the slides",
      "source_sentence": "Please send the slides by Thursday.",
      "deadline_text": "by Thursday",
      "source_type": "paste",
      "source_message_id": "paste-42",
      "suggestion_id": "ad4300214994aaa49a7a0bfd4fed33259bf84391597c4929d4333d8b208105b0",
      "due_date": "2026-12-17",
      "category": "work",
      "urgency": "high"
    },
    {
      "title": "Confirm attendance",
      "source_sentence": "Can you confirm attendance?",
      "deadline_text": null,
      "source_type": "paste",
      "source_message_id": "paste-42",
      "suggestion_id": "b0b3def89c69f780bb0ac1481d8c143277dd389ebec06ea2e4b663b4e47cf20f",
      "due_date": null,
      "category": "uncertain",
      "urgency": "uncertain"
    }
  ],
  "method": "local-rules",
  "fallback_reason": null,
  "date_changes": [],
  "event": null,
  "rejected_ids": []
}
```

An informational message returns an empty array. The local provider considers up to 100 request candidates. Dates and times belong to individual clauses. If a clause lacks a recognized deadline or contains competing dates, `deadline_text` is null. Whitespace in the deadline may be normalized. The source sentence preserves line breaks. The optional `received_at` (ISO 8601 with offset) and `time_zone` (IANA name, default Asia/Kolkata) say when the message arrived and where the user is. A clear phrase such as "tomorrow", "by Thursday" or "25 December 2026" resolves to `due_date` (YYYY-MM-DD) relative to the arrival day in that zone. Unclear phrases ("next Friday", the same weekday as arrival, a time with no day, impossible dates) leave `due_date` null so the user can confirm it. `deadline_text` always keeps the original wording. The legacy `POST /api/email/review` accepts and returns the same shapes. Reviewing never creates a task.

## Task endpoints

| Method and path | Input | Success |
| --- | --- | --- |
| POST /tasks | One complete suggestion, or a manual title with optional source, deadline and review flag | 201 with a task. Resubmitting an existing confirmation returns the current task for that owner. |
| GET /tasks | None | 200 with a task array |
| PATCH /tasks/{id} | At least one of title, deadline_text, due_date, needs_deadline_review, completed, scheduled_start and scheduled_end | 200 with the updated task. Only deadline_text, due_date and the schedule may be explicitly null. The review flag is set while a task has neither. The schedule is set or cleared as a pair (start and end with offsets, 5 minutes to 12 hours). Clearing it while a Google Calendar event exists returns 409 `remove_from_calendar_first`. |
| DELETE /tasks/{id} | None | 204 with no body |
| GET /calendar/range?first=&last=&time_zone= | Both days in YYYY-MM-DD, at most 42 days | 200 with read-only Google Calendar events for those days (samples for a test user). 503 when no calendar is connected, 409 `calendar_reconnect_required`, 502 `calendar_unavailable`, 422 for a bad range. Used by the month view. |
| GET /briefing/today | Optional local_date query in YYYY-MM-DD | 200 with local_date, headline, events, tasks and warnings |
| POST /briefing/ai-summary | `{ "external_processing_consent": true }`, optional `local_date` and `time_zone` query | 200 with `summary`, `source` (`gemini` or `local`) and `fallback_reason` (`consent_required`, `not_available`, `provider_failed`). Calls Gemini only with consent and only where the server has `REVIEW_PROVIDER=gemini` and a key |

Example task response

```json
{
  "id": "aabfda52-46f0-429b-8c35-bf244184aa74",
  "title": "Confirm attendance",
  "source_sentence": "Can you confirm attendance?",
  "deadline_text": null,
  "due_date": null,
  "scheduled_start": null,
  "scheduled_end": null,
  "calendar_event_id": null,
  "category": "uncertain",
  "urgency": "uncertain",
  "subtasks": [],
  "source_type": "paste",
  "source_message_id": "paste-42",
  "suggestion_id": "b0b3def89c69f780bb0ac1481d8c143277dd389ebec06ea2e4b663b4e47cf20f",
  "needs_deadline_review": true,
  "completed": false,
  "created_at": "2026-01-15T10:00:00Z"
}
```

Titles are 1–300 characters, source sentences 1–20,000 and deadlines 1–120 when present. Flags are strict JSON booleans. The default create source is `manual`. For paste and email tasks the source sentence is required. Never send a user ID. See [storage and retries](database.md) for confirmation keys and legacy handling.

## Status and errors

All API responses include `Cache-Control: no-store`. `GET /health` reports storage mode outside the API prefix. `GET /api/v1/auth/status` reports disconnected Google OAuth. `GET /api/v1/calendar/events` returns 503 when no calendar is connected. The briefing returns all owned tasks and, when a calendar is connected, its events, free time and the tasks grouped as overdue, due today and needing a date. See `docs/week-6.md`.

| HTTP status | Meaning |
| --- | --- |
| 401 | No development identity is available. OAuth is pending. |
| 403 | Origin rejected for a write |
| 404 | Task missing or outside the caller's scope |
| 422 | Invalid fields or malformed JSON. The response is `{"detail":"Invalid request"}`. |
| 500 | Unexpected error with a generic message |
| 503 | Provider unavailable, invalid provider output or disconnected calendar |

Avoid logging request bodies, provider output or personal task content. The default local server accepts the Vite origins on port 5173 and does not enable credentialed CORS.


## Week 2 additions

All routes below are under `/api/v1`. Only `/auth/*` and `/health` work without signing in.

- `GET /auth/status` returns `mode` (`local`, `dev` or `google`), whether Google is configured and, in dev mode, the test users.
- `GET /auth/session` returns `{authenticated, mode, user}` or 401.
- `GET /auth/google/login` redirects to Google. `GET /auth/google/callback` completes sign-in and redirects to the app. Failures redirect with `?auth_error=<code>`.
- `POST /auth/dev/login` with `{"email": "..."}` signs in an approved test user. Development only.
- `POST /auth/logout` returns 204 and deletes the session.
- `GET /inbox/messages` and `GET /inbox/messages/{id}` return synthetic messages with `source: "fixture"`.
- `POST /emails/review` accepts an optional `external_processing_consent` (default `false`) and returns an extra `fallback_reason`: `null`, `consent_required` or `provider_failed`.

## Week 3 additions

- `GET /auth/gmail/status` (signed in) returns `{available, connected, scope}`. `available` is false outside Google sign-in or when token encryption is not configured.
- `GET /auth/gmail/connect` (Google sign-in only) redirects to Google for `gmail.readonly`. The grant returns to the normal Google callback and is stored only if it belongs to the signed-in account.
- `POST /auth/gmail/disconnect` deletes the stored token, then asks Google to revoke it. Returns `{connected: false, revoked: bool}`.
- `GET /inbox/messages` and `/inbox/messages/{id}` return `source: "gmail"` for a connected user and `source: "fixture"` otherwise. Gmail permission that expired or was revoked returns 409 `gmail_reconnect_required`. A Gmail outage returns 502 `gmail_unavailable`.

## Account and dates

- `GET /account/summary` (signed in) returns `{email, task_count, gmail_connected, external_ai_available, storage}`.
- `DELETE /account/data` (signed in) deletes the user's saved tasks, removes and revokes the Gmail token, ends every session of that user and clears the cookie. It returns `{tasks_deleted, gmail_disconnected, gmail_revoked, signed_out}`. Local data is removed first, so access ends even if Google cannot be reached.

## Weeks 1 to 4 completion

Details are in [week-1-4-completion.md](week-1-4-completion.md).

- `POST /emails/review` also accepts optional `sender` and `subject` (used only to name people in an event preview, never stored). The response adds `date_changes` (definite changes of date for saved tasks, each with the task's and the email's sentence), `event` (an event preview or null) and `rejected_ids` (suggestions rejected earlier). Each suggestion has `category` and `urgency`.
- Tasks have `category`, `urgency` and `subtasks` (ordered steps with `id`, `title`, `effort_minutes`, `depends_on`, `done`). `PATCH /tasks/{id}` accepts all three. A step may depend only on an earlier step.
- `POST /tasks/{id}/subtasks/suggest` returns suggested steps and saves nothing. `PUT /tasks/{id}/subtasks` with `{"selected": ["s1", "s3"]}` saves only those steps in their order.
- `POST /suggestions/reject` and `/suggestions/unreject` take `{source_type, source_message_id, suggestion_id, title}`.
- `GET /activity?limit=` returns `{events: [{id, at, kind, detail}]}`, newest first, for the signed-in user. `POST /activity/consent` takes `{scope: "email_review" | "daily_summary", granted}`.
- `GET /briefing/today` adds `workload` (`work_minutes`, `free_minutes`, `shortfall_minutes`, `spare_minutes`, `basis`, `items`) and `conflicts`.
- `POST /briefing/plan` takes `{"external_processing_consent": bool}` and optional `local_date` and `time_zone`. It returns `generated_at`, `narrative` and `narrative_source` (`template` or `gemini`), `entries`, `unplaced`, `workload`, `conflicts`, `sources` and `warnings`.
