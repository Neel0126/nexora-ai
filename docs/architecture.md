# Nexora architecture

## Week 1 dashboard wireframe

```text
 Nexora              Email review     My tasks                Local mode   Help
 ──────────────────────────────────────────────────────────────────────────────
 Email review
 Turn requests in your email into actionable tasks.

 ┌──────────────────────────────────┐   ┌─────────────────────────────────────┐
 │ Email content          Examples ▾│   │ Suggested tasks  2     Deselect all │
 │ ┌──────────────────────────────┐ │   │ ┌─────────────────────────────────┐ │
 │ │ Paste or edit a message      │ │   │ │ ☑ Send the slides             ▾ │ │
 │ │                              │ │   │ │   Thursday                      │ │
 │ │                              │ │   │ └─────────────────────────────────┘ │
 │ │                              │ │   │ ┌─────────────────────────────────┐ │
 │ │                              │ │   │ │ ☑ Confirm attendance          ▾ │ │
 │ │ 84 characters  Summary Clear │ │   │ │   No deadline                   │ │
 │ └──────────────────────────────┘ │   │ └─────────────────────────────────┘ │
 │         [Analyze email]          │   │         [Add to my tasks (2)]       │
 └──────────────────────────────────┘   └─────────────────────────────────────┘
```

The editor stacks above results on narrow screens. The initial product launch example goes through the same API as pasted text. Pasting over an untouched sample replaces it. Editing invalidates results and aborts the in-flight request. The summary and original source sentences are available on demand. A successful empty result, a pending request and a failed request have separate states.

## Request path

1. React 19 renders the dashboard with TypeScript, Tailwind CSS and local assets. The Vite server proxies relative `/api` and `/health` requests to FastAPI on port 8000. The server binds to loopback for development.
2. `frontend/src/hooks/useEmailReview.ts` sends the body through the typed client in `services/api.ts`. FastAPI validates it with `app/schemas/email.py`. See the [HTTP contract](api.md).
3. `EmailReviewService` calls `split_unquoted_sentences` to cut off common reply and signature markers, split lines and sentences, skip greetings and remove exact duplicates in order. The extractor recognizes English request openings and selected imperative verbs, skips negations and some informational phrases, and matches the first supported date phrase. A short title removes polite openings and trailing dates. The source remains available for comparison.
4. The summary uses the opening content and up to two requests, capped at 400 characters. Preview is stateless. The app does not send messages to Gmail, Gemini or any other provider.
5. Adding selected items sends one task request per item. Each confirmed result updates React context. If a save fails, the UI keeps successful saves and offers a retry for the remaining items. My tasks loads the briefing for the local date and supports completion changes.

## Boundaries

The local API has one shared identity, `local-user`. Run one worker and use sample data. Tasks and their source sentences stay in memory until restart. The [MongoDB schema](database.md) defines the intended durable representation. Connecting MongoDB requires a repository implementation and authenticated owner scoping. The existing Google and AI adapters are placeholders for later milestones.

The rules may miss indirect requests, inline greetings and compound requests. They can mistake a meeting date for a deadline. Relative phrases stay as text and do not move with the calendar. Always compare the suggestion with its source. Treat email content as untrusted text and keep send and calendar write permissions disabled.
