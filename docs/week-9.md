# Week 9: private pilot deployment

Goal: a small, private copy of Nexora on a public https address that only approved test users can sign in to. Use test accounts and synthetic mail first. Email sending stays disabled. Calendar changes are off unless a person allows adding task events (see `docs/scheduling.md`).

## What was built (and tested locally)

| Area | What it does |
| --- | --- |
| Startup check | With `ENVIRONMENT=production` the server refuses to start unless sign-in, https addresses, allowed hosts, MongoDB and a valid token key are all set. The error names each setting, never a value |
| One address | `FRONTEND_DIST` makes the server serve the built web app and the API together, so cookies are same-site and CORS is not needed in practice |
| Hosts and origins | Only `ALLOWED_HOSTS` are answered. Changes from another origin get 403 |
| Rate limits | Per visitor: 30 sign-in calls, 20 review calls and 300 other API calls a minute. Over the limit: 429 with `Retry-After`. `TRUSTED_PROXY_COUNT` says how many proxies to believe for the visitor's address |
| Safe logs | One JSON line per request: time, request id, method, path, status, milliseconds. No query string (OAuth codes), headers, cookies, bodies, email text, task titles, tokens or addresses |
| Headers | CSP, frame denial, no sniffing, no referrer, HSTS, `no-store` for everything except hashed assets |
| Hidden surfaces | `/docs`, `/redoc` and `/openapi.json` are off. `/health` shows no database name. Development sign-in does not exist |
| Packaging | `Dockerfile` (web build, then a non-root Python image, no access log), `docker-compose.yml` (app plus its own MongoDB, not published), `.dockerignore`, `backend/env.production.template` |
| Outside check | `smoke.sh <address>` checks a running copy from outside, signing in nowhere |

Tests: `backend/tests/test_week9_deploy.py` (20 tests). Run on this machine with a real production-mode server and a throwaway database: refusal on missing settings, page, assets, deep links, headers, 429 after 30 calls with another visitor unaffected, no secrets in the log, `smoke.sh` all green. The same script fails loudly against a development server.

**Not tested here:** the Docker build and compose file (Docker is not installed on this machine), a real hosting service, a real https certificate, and real Google sign-in on the public address. Treat the first deploy as the test of those.

## Deploy steps

1. **Pick a host** that gives you https and runs a container or Python: a small VPS with Caddy, Render, Railway, Fly.io or Cloud Run. Any of them works with the same image. Run exactly one instance: sessions and rate limits are per process.
2. **Pick MongoDB**: Atlas (free tier is fine) or the compose one. Create a dedicated database user for `MONGODB_DB`, allow only the host's address, and turn on backups.
3. **Generate the token key once** and store it in the host's secret settings: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Losing or changing it disconnects everyone's Gmail and Calendar.
4. **Fill in the settings** from `backend/env.production.template` in the host's environment or secret settings (never in the repository). Set `TRUSTED_PROXY_COUNT=1` behind one proxy.
5. **Google Cloud**: add `https://<your-address>/api/v1/auth/google/callback` as an authorized redirect URI. Keep the app in Testing with only the pilot users listed. Make sure the Gmail and Calendar APIs are enabled and the read-only scopes are on the consent screen.
6. **Build and start**: `docker build -t nexora .` then run it with the environment. Locally with its own MongoDB: `docker compose up --build`.
7. **Check from outside**: `bash smoke.sh https://<your-address>`. Every line must say ok.
8. **Check by hand** with your own test accounts: sign in, Connect Gmail, review a synthetic email, confirm a task, Connect Calendar, open Today, Disconnect each, Delete my data. Then sign in as a second test user and confirm nothing of the first user's shows.
9. Restart the service once and confirm you are still signed in and tasks remain.

## Pilot rules

- Only people on `ALLOWED_TEST_USERS` and on Google's test-user list can sign in. Start with 2 or 3.
- `REVIEW_PROVIDER=local`. The week 8 evaluation did not justify sending email text to Gemini. If it is ever turned on, tell testers first.
- Synthetic or test mail only until the team has checked isolation, disconnect and deletion on the live address.
- Do not look at testers' data. There is no admin view by design. A tester who wants everything gone uses Delete my data.

## Running it

- **Uptime**: point any free uptime monitor at `/health`. It reports `status: degraded` when MongoDB is unreachable, and the page answers 503 for data calls in that case.
- **Logs**: read the host's log stream. Search by `request_id` (also sent back as `X-Request-ID`). Expect `429` entries if someone hammers sign-in.
- **Backups**: confirm Atlas backups (or a `mongodump` job) exist and that one has been restored once into a throwaway database.
- **Secrets rotation**: Google client secret and Gemini key can be replaced at any time and restarted. Replacing `TOKEN_ENCRYPTION_KEY` requires everyone to reconnect.
- **Switching it off**: stop the service. Data stays in MongoDB until you drop the database or users run Delete my data.

## Limits to tell the team

- One instance only. Rate limits and the in-memory part of sessions are per process (sessions themselves survive restarts through MongoDB).
- No email verification beyond Google's. The allowlist is the access control.
- The Docker files were written but not run on this machine.
- Real Google, real calendar and the second-account checks are still hand tests.
