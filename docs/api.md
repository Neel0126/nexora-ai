# HTTP contract

Use JSON and the prefix `/api/v1`. FastAPI generates [interactive documentation](http://127.0.0.1:8000/docs) and [OpenAPI](http://127.0.0.1:8000/openapi.json) from the Pydantic schemas. The frontend mirrors response fields in `src/types/index.ts`.

## POST /api/v1/emails/review

The only request field is `body`, a string of 1–20,000 characters after trimming whitespace.

```json
{"body":"Please send the slides by Thursday. Can you confirm attendance?"}
```

A successful review returns HTTP 200 and `Cache-Control: no-store`.

```json
{
  "summary": "Please send the slides by Thursday. Can you confirm attendance?",
  "suggestions": [
    {
      "title": "Send the slides",
      "source_sentence": "Please send the slides by Thursday.",
      "deadline_text": "by Thursday"
    },
    {
      "title": "Confirm attendance",
      "source_sentence": "Can you confirm attendance?",
      "deadline_text": null
    }
  ],
  "method": "local-rules"
}
```

An informational message returns an empty array. The API preserves the first recognized phrase such as today, tomorrow, a weekday or an ISO date. It makes no time zone conversion or date inference. The legacy `POST /api/email/review` accepts and returns the same shapes. Reviewing never creates a task.

## Task endpoints

| Method and path | Input | Success |
| --- | --- | --- |
| POST /tasks | A suggestion object, or a title with optional source, deadline and review flag | 201 with a task. Repeating the same source for the same user returns the existing task. |
| GET /tasks | None | 200 with a task array |
| PATCH /tasks/{id} | Any subset of title, deadline_text, needs_deadline_review and completed | 200 with the updated task. Null fields are ignored. |
| DELETE /tasks/{id} | None | 204 with no body |
| GET /briefing/today | Optional local_date query in YYYY-MM-DD | 200 with local_date, headline, events, tasks and warnings |

Example task response

```json
{
  "id": "aabfda52-46f0-429b-8c35-bf244184aa74",
  "title": "Confirm attendance",
  "source_sentence": "Can you confirm attendance?",
  "deadline_text": null,
  "needs_deadline_review": true,
  "completed": false,
  "created_at": "2026-01-15T10:00:00Z"
}
```

The [schema](database.md) specifies field bounds. Invalid requests return HTTP 422 with a `detail` array of validation errors. Unknown task IDs return HTTP 404 with `{"detail":"Task not found"}`. Do not log request bodies or validation details containing pasted text. The health check at `GET /health` reports the active repository driver.
