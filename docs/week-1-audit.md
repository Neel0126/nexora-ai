# Week 1 audit · Nexora

**Decision** — Continue Week 2 development with synthetic data. Keep the app on loopback. Verified authentication, durable storage, consent for external processing and operational safeguards are still pending.

## Scope and baseline

Reviewed the tracked frontend, backend, tests, configuration, documentation, manifests and lockfile at `4965a1b`. The working tree was clean at the start. Changes are local. The React dashboard layout, manual confirmation flow, FastAPI routes and in-memory storage remain in place. There are no new runtime or test dependencies.

The initial suite passed despite reproducible failures. The wrapped internship message produced just one suggestion, cut off the time and lost the interview time range from the summary. A signature generated an extra task. An invalid payload returned its rejected value in the response. The task list lacked a cache policy.

## Findings and disposition

Severity reflects impact in the intended local prototype and risk if reused. No critical issue was confirmed in the tested local workflow. This is an application review, not a penetration test or a production certification.

| Severity | Original issue and impact | Implemented correction |
| --- | --- | --- |
| High | A shared default owner was embedded in services and applied in every environment. | A replaceable server dependency supplies the identity in local development. Outside development the API rejects access. Creation, listing, updates, deletion and briefing all require an explicit owner. |
| High | Matching on sentence text collapsed independent actions and messages. The UI also keyed checkboxes and saved state by sentence. | Use source type, message ID and suggestion ID in both layers. Include owner in the repository index. Keep a legacy fallback. |
| High | An unsynchronized scan followed by insert could create duplicates. Returned objects could mutate the store. | Lock indexed confirmations and partial updates. Return immutable snapshots. Each application owns its repository. |
| High | Sentence splitting lost wrapped times and merged coordinated actions. A single date could be interpreted as applying to both tasks. | Keep source spans intact, separate supported actions and extract deadlines per clause. Assert the two interview tasks, summary and absence of side effects. |
| High | Validation errors echoed input. Sensitive responses had inconsistent cache controls. | Return generic errors, disable response caching, reject unexpected origins for writes and restrict trusted hosts. No email or provider output is logged by application code. |
| Medium | The provider protocol described configuration only. Output had no source validation or consent boundary. | Inject a local implementation, validate structured candidate fields, check source and deadline text, and deny external providers before passing data. |
| Medium | Duplicate instructions, numbered lists, signatures, quoted history, unrelated recipients, cancelled requests and uncertain dates could produce incorrect tasks. | Added scoped English rules and a labelled regression set. Some cases remain ambiguous. |
| Medium | A delayed list or briefing response could overwrite a newer save. Duplicate clicks and partial retries could select the wrong rows. | Abort stale reads and ignore obsolete responses. Guard saves, record each success and retry remaining selections only. Handle the double-click that otherwise opened My tasks after a fast save. |
| Medium | Empty patches, coerced flags and inconsistent handling of cleared deadlines made updates misleading. | Validate strict fields, reject empty patches and distinguish explicit deadline removal from omission. |
| Medium | A disconnected calendar appeared to be a successful zero-event sync. | Return 503 from the reserved endpoint. Show a warning in the briefing and task screen. |
| Low | Task loading errors lacked an actionable retry and long labels could overflow. | Added retry, status and input descriptions, preserved drafts on failed reanalysis, and checked responsive controls. |
| Low | Legacy handler duplication, startup configuration defaults, stale API examples and a proposed sentence-only unique index risked divergence. | Reuse the review handler, instantiate application settings at startup, execute API examples in a test and document the replacement index. |

## Architectural decisions and files

- [Application and routes](../backend/app/main.py) compose the API, safe errors and dependencies. [Configuration](../backend/app/core/config.py) reads process variables. [Dependencies](../backend/app/core/dependencies.py) are the replacement points for identity, store and review provider.
- [Email service](../backend/app/services/email_service.py), [provider contract](../backend/app/ai/providers/base.py), [local adapter](../backend/app/ai/providers/local.py), [preprocessing](../backend/app/utils/text.py) and [extraction](../backend/app/ai/extraction.py) separate review from persistence and integrations.
- [Task service](../backend/app/services/task_service.py), [task schema](../backend/app/schemas/task.py), [immutable model](../backend/app/models/task.py) and [repository](../backend/app/repositories/task_repository.py) enforce explicit ownership, retry handling and atomic writes. The repository protocol lets a future persistent adapter replace the local one.
- [Review hook](../frontend/src/hooks/useEmailReview.ts), [client](../frontend/src/services/api.ts), [selection logic](../frontend/src/services/review.ts), [store](../frontend/src/store/appStore.tsx) and the existing pages manage timeouts, cancellation, retries and accessible status. Vite can target a separate loopback API port.
- [Architecture](architecture.md), [HTTP contract](api.md), [database plan](database.md) and [setup](../README.md) describe the current flow, status codes, identity semantics and placeholders.

## Verification

Windows PowerShell, Python 3.12.13 and 3.14.6, Node 26.5.0 and npm 11.17.0. The Python 3.12 test environment was separate from the existing Python 3.14 environment.

| Command | Before | After |
| --- | --- | --- |
| Backend `python -m unittest -v` | 18 passed on each interpreter | 37 passed on each interpreter, no skipped tests |
| Frontend `npm ci` | Passed after closing Vite to release a native Windows file lock | Passed from the unchanged lockfile |
| Frontend `npm run build` | TypeScript and Vite passed | TypeScript and Vite passed |
| Frontend `tsc --noEmit` | Type checking covered by build | Passed separately |
| Frontend `npm test` | No test command existed | 6 Node tests passed, no skips |

Two existing exact response checks now include deterministic provenance fields. An existing service test supplies the explicit owner. Every original assertion about titles, deadlines, original sentences, confirmation and briefing behavior remains covered.

- [API tests](../backend/tests/test_api_v1.py), [original review tests](../backend/tests/test_email_review.py) and [service tests](../backend/tests/test_services.py) cover both review routes, source and bounds, examples, health, auth status, task flow and documentation examples.
- [Review regressions](../backend/tests/test_review_regression.py) run [16 labelled emails](../backend/tests/emails.json) as subtests and check wrapping, cancellation, long titles, provider overrides, malformed output, grounding and blocking external processing.
- [Integrity tests](../backend/tests/test_task_integrity.py) cover ownership, duplicate confirmation across messages, legacy and manual create, patch and delete, reconfirmation, separate application state, immutable snapshots, UTC timestamps, simultaneous confirmations from 12 workers for two users, origin checks and redacted errors.
- [Frontend tests](../frontend/tests/review.test.mjs) cover independent selection, partial failure and retry, mismatched confirmation, request cancellation, invalid responses and informational results. These exercise the client and selection logic. They do not mount React.
- Browser checks used a separate API process on port 8001 to protect an existing session on port 8000. Verified paste, Ctrl+Enter, independent saves from a single sentence, completion, repeated analysis, fresh identical paste, edit invalidation, whitespace, informational mail, offline save and review failures, retry and rapid double-click. Checked horizontal overflow and clipped buttons at 375, 740 and 1024 pixels. No deterministic delayed-network browser simulation or screen reader audit was performed.

No configured lint command existed. No live Google, Gemini, MongoDB or production tests were attempted. The pinned test stack warns that Starlette's current httpx test transport is deprecated. npm reported an esbuild install-script approval warning. The production build succeeded without changing the approval settings.

## Residual risks and Week 2 priorities

1. **Identity and consent.** The local identity is shared by anyone able to reach the development server. An untrusted reverse proxy would defeat loopback assumptions. Keep the server private. Add verified authentication, permission checks, revocation and data deletion before personal data use. Never let email text, proposed tool calls or client identifiers authorize an action.
2. **Reliability.** One worker stores records in memory without pagination, quotas or crash recovery. A restart clears them. Implement and test the proposed owner-scoped unique index and atomic upsert before running multiple workers. Legacy clients cannot distinguish identical source messages without IDs.
3. **Extraction quality.** The rules can miss indirect instructions, shared objects, unconventional signatures or cancellation references. A displayed date is a phrase, not a resolved time. Source checks cannot establish semantic correctness. Evaluate future structured output against the same labelled messages with a larger holdout set and explicit consent. Preserve local review and human confirmation.
4. **Operations.** Add a browser automation suite with controlled latency, a lint configuration, redacted request diagnostics, transport-level size limits, retention rules and a test-client upgrade plan. Field limits apply after request parsing. No full authorization, audit logging or deployment hardening is present.
