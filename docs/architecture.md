# Nexora architecture

## Week 1 dashboard wireframe

```text
 Nexora              Inbox            Calendar                Local mode   Help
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

## Request path and decision boundaries

Nexora remains a modular monolith. React and FastAPI communicate over JSON. One API process owns the in-memory task repository. There are no background agents, queues or tool calls.

1. **Browser.** Vite proxies relative requests to FastAPI on loopback. A new full paste receives a random message ID. The editor reuses that ID across retries, cancels pending analysis on edits and renders text through React. The task store ignores fetch results that predate a newer refresh or write.
2. **HTTP.** The application factory binds settings and one repository to each app. `get_current_user` resolves a development identity for local requests. Task and briefing routes pass this value to services explicitly. Pydantic rejects unknown fields and invalid field types. The API suppresses raw validation inputs and sets no-store headers.
3. **Preview.** Both review routes use the same handler. `EmailReviewService` segments the email and passes copies of source spans to an injected `AIProvider`. The provider has no repository dependency. A provider marked external is blocked before it receives any text. The server validates the resulting summary, titles, exact source membership and deadline substrings before assigning identifiers. These checks cannot prove that a proposed interpretation is correct.
4. **Local extraction.** The local adapter separates common quoted replies and signatures, keeps wrapped sentence spans, identifies direct requests, splits supported coordinated actions, checks for negation and attaches at most one explicit time phrase per clause. Source sentences retain their original line breaks. Titles are capped at 300 characters. Summaries retain opening context and up to two requests, within 400 characters. Extraction stops at 100 candidates before deduplication.
5. **Confirmation.** The UI sends one create request per selected suggestion after the user chooses Add. A failed request preserves earlier successes. The selection helper excludes tasks already saved for that source and suggestion. The API treats task creation as a separate explicit command. Review never saves tasks, sends messages or creates events.
6. **Storage.** `TaskService` supplies ownership, legacy identity and deadline review rules. `TaskRepository` specifies user-scoped reads, insert-or-return-existing, partial updates and deletion. Immutable records prevent writes through previously returned objects. The in-process lock protects both the ID map and confirmation index.
7. **Briefing.** The service orders all of the requesting user's tasks with open tasks first. The date labels the snapshot. It does not filter tasks by date. Calendar is disconnected and the response contains a warning.

## Replacement points

Use FastAPI dependency overrides for the current user, repository and provider. Agent code can reuse the services without importing routers. Introduce a verified session before accepting multiple users. Authorization checks and an audit record of actor, action, resource ID and result belong around the explicit command, separate from untrusted content. No audit trail or session system exists yet.

A future provider must return the same validated candidate shape. Add a server-side, revocable consent decision and a data minimization policy before allowing any external transfer. Keep local review available and report the actual method. The Gemini and Google modules are placeholders. No cloud credentials are needed.

## Limits

The rules recognize a subset of English imperatives, weekdays, full month names, ISO dates and times. Indirect assignments, pronouns, shared objects, forwarded formats and cancellation scope remain ambiguous. A cancellation referring to a previous request suppresses only the preceding candidate. A date inside a request may describe an event. Relative terms stay literal. See [the audit](week-1-audit.md) and [labelled examples](../backend/tests/emails.json) before expanding language coverage.
