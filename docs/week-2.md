# Week 2 · Sign-in and a measurable AI baseline

## What was built

| Area | Result |
|---|---|
| Google sign-in | OpenID Connect authorization-code flow with PKCE, `state` bound to a cookie, `nonce`, issuer, audience, expiry and verified-email checks. Only `openid email profile` are requested. No Google token is stored. |
| Approved users | `ALLOWED_TEST_USERS` is an allowlist. Any other Google account is turned away after sign-in. |
| Sessions | A random ID in an `HttpOnly`, `SameSite=Lax` cookie (`Secure` outside development) names a server-side record. Sign-out deletes it, so a copied cookie stops working. Sessions expire after `SESSION_TTL_HOURS`. Records are in memory, so a restart signs everyone out. |
| Protected endpoint | `GET /api/v1/auth/session` returns the user or 401. Every other route except `/auth/*` and `/health` requires a session. |
| Signed-in user ID | The backend reads it only from the server-side session: `google:<sub>` or `dev:<email>`. It is never taken from the request body, email text or model output. Tasks are owner-scoped by this ID. |
| Fake inbox | `GET /api/v1/inbox/messages` and `/inbox/messages/{id}` serve five synthetic emails (including a prompt-injection one). Fields match what the Gmail client will return in Week 3, with `source: "fixture"`. The review page has a **Sample inbox** menu. |
| Gemini | Structured output through `generateContent`, key in a request header, temperature 0, 12 s timeout. The email is sent as JSON data under a system prompt that says to ignore instructions inside it. |
| Validation and fallback | Output is checked with Pydantic, then each `source_sentence` must be a sentence of the email and each `deadline_text` must appear in it. Any failure (timeout, HTTP error, bad JSON, wrong shape, invented quote) falls back to local rules. The response has `method` and `fallback_reason`. |
| Consent | An external model is called only when the request has `external_processing_consent: true`. Otherwise local rules run and `fallback_reason` is `consent_required`. The UI does not send consent yet; the consent screen arrives in Week 5. |
| Evaluation | 30 labelled emails in `backend/eval/labelled_emails.json`: 20 `dev`, 10 `holdout`. `python -m eval.compare` scores the methods. The holdout split refuses to run without `--final`. |

## Run it

Backend with the synthetic test users (no Google account or key needed):

```bash
cd backend
AUTH_MODE=dev .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --no-proxy-headers --no-access-log
```

Frontend as in the README, then choose `test1@nexora.test`.

For real Google sign-in, create an OAuth client in Google Cloud, add the redirect URI from `.env.example` (and the deployed one later), then export `AUTH_MODE=google`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `ALLOWED_TEST_USERS` for the two test accounts.

To compare with Gemini on synthetic emails only:

```bash
GEMINI_API_KEY=... .venv/bin/python -m eval.compare --gemini --consent
```

## Baseline on the 20 dev emails (local rules)

| Method | Emails | Labelled | Correct | Deadline wrong | Missed | False |
|---|---|---|---|---|---|---|
| Local rules | 20 | 20 | 19 | 1 | 0 | 0 |
| Gemini | 20 | 20 | 18 | 2 | 0 | 2 |

Gemini was run on the 20 dev emails with synthetic data only (2 of its 20 answers fell back to local rules). It made two false tasks (a cancelled request and a request addressed to another recipient) and one extra wrong deadline ("by Monday or Tuesday" where none was expected). Local rules were better on this small set, so Gemini is a fallback comparison, not an upgrade yet.

The one local mistake is a deadline: "by end of day Friday" is returned as "Friday". Treat the local number with care. Sixteen of these emails were used to tune the local rules in Week 1, so a perfect score there says little. The 10 holdout emails have not been run and should be run once in Week 8.

## Demo checklist

- [ ] Signed out, `GET /api/v1/tasks` returns 401 and the app shows the sign-in page.
- [ ] Sign in as a test user, review a sample inbox message, sign out, and the same cookie no longer works.
- [ ] A second test user sees none of the first user's tasks.
- [ ] Run the same email through local rules and Gemini and compare.
- [ ] Block Gemini (wrong key, or `GEMINI_TIMEOUT_SECONDS=0.001`) and see `method: local-rules` with `fallback_reason: provider_failed`.

## Known limits

- Sessions and tasks are in memory. MongoDB comes in Week 4.
- Local rules and the allowlist are checked in tests with a mocked Google. The real Google redirect has not been exercised end to end.
- The Gemini model name is a default taken from current docs. Change `GEMINI_MODEL` if Google retires it.
- The session cookie is `SameSite=Lax`, and write requests are also checked against allowed origins. There is no CSRF token yet.
