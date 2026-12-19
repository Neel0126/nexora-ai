# Reliability and AI evaluation

This file is in two parts. Reliability is done. The AI evaluation is not started: the held-out emails are run once, after the dev results and the code are final.

## Reliability

### Audit of outside calls

| Call | Timeout | When it fails |
| --- | --- | --- |
| Gemini | 12 s (setting) | Falls back to local rules with `fallback_reason: provider_failed`. Timeout, network, HTTP errors, unreadable or ungrounded output are all covered by tests. No key or email text appears in errors |
| Gmail | 10 s | 409 `gmail_reconnect_required` or 502 `gmail_unavailable` |
| Calendar | 10 s | Today still shows the tasks, with "reconnect" or "could not be reached" |
| Google token, refresh and revoke | 10 s | Disconnect and delete always remove the local copy first |
| MongoDB | 3 s server selection | At start: development falls back to memory with a warning, other environments refuse to start. Mid-request: 503 `storage_unavailable` |

### Changes

- **Sessions and tokens survive a restart.** With MongoDB as the storage, sessions are also saved (collection `sessions`) and encrypted Gmail and Calendar tokens too (`provider_tokens`). Only a SHA-256 of each session ID is stored, so a copy of the database cannot be used to sign in. Tokens are stored exactly as encrypted in memory, so they need the same `TOKEN_ENCRYPTION_KEY` after a restart. With another key they cannot be read, the record is removed and the user reconnects. Without a configured key tokens are not saved at all.
- **Storage failures never grant access.** A failed lookup means "no session" or "not connected". If a logout or token removal cannot be saved, it is remembered for the rest of that run. Across a restart in that rare case the session could return, which is why removal is also attempted first and expiry is checked on every read.
- **Sign-in in progress is not saved.** A restart during the Google redirect makes the user press the button again.
- **A database outage mid-request is a plain 503** `storage_unavailable`, with no driver text, host or password. The app says: "Your tasks could not be saved or loaded right now. Nothing was lost. Try again in a moment."
- **`/health` checks the database now.** `database.reachable` is true or false, and `status` is `degraded` when it is false. Memory storage is always `ok`.
- Delete my data also removes the stored sessions and tokens.

### Checks

| Check | Result |
| --- | --- |
| Signed-in user and tasks survive a restart (real MongoDB) | tests pass, and tried live: kill, restart, same cookie |
| Logout stays logged out after a restart | tests pass, and tried live |
| The database holds only a hash of the session ID | test passes |
| Expired session not revived | test passes |
| Tokens survive with the same key, not with another; stored encrypted; not saved without a key | tests pass |
| Delete my data empties stored sessions and tokens | test passes |
| Storage failure: sessions and tokens keep working in memory, removal sticks, no access granted | tests pass |
| Database outage mid-request: 503 without secrets; `/health` degraded | tests pass |
| 16 parallel confirmations of one suggestion save one task | test passes (real MongoDB) |
| 60 parallel requests from two users: no task ever crosses users | test passes |
| Deleting one user's data while another works | test passes |

### Not covered

- A real MongoDB being stopped while the server runs. The failure is simulated by a backend that raises the driver's errors.
- Several server processes. The app assumes one process (pending sign-ins and the revoked-this-run set are in memory).

## AI evaluation (to do)

- Re-run the 20 dev emails for local rules and Gemini.
- Adversarial emails (prompt injection) through both methods.
- Run the 10 held-out emails once, with `--final`, and record every mistake by type.
- Written decision on Gemini as an opt-in.
