# Reliability and AI evaluation

This file is in two parts. Reliability is done. The AI evaluation is done: the dev set, the adversarial emails and the one-time holdout run.

## Reliability

### Audit of outside calls

| Call | Timeout | When it fails |
| --- | --- | --- |
| Gemini | 12 s (setting). One short retry on 429 and 503 | Falls back to local rules with `fallback_reason: provider_failed`. Timeout, network, HTTP errors, unreadable or ungrounded output are all covered by tests. No key or email text appears in errors |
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

## AI evaluation

Status: done. The 10 held-out emails were run **once** (2026-12-19) on the committed code, and the result is saved in `backend/eval/holdout_result.json`. The tool now refuses to run the holdout split again while that file exists. Nothing was tuned on the holdout, and nothing may be: any change to the local rules or the prompt from now on makes these numbers stale.

All emails are synthetic. Gemini model used: `gemini-3.5-flash-lite`, temperature 0, run on 2026-12-19.

### Dev set (20 emails, 20 labelled tasks)

| Method | Correct | Deadline wrong | Missed | False tasks | Fell back | Precision | Recall |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Local rules | 19 | 1 | 0 | 0 | n/a | 1.00 | 1.00 |
| Gemini, first run | 18 | 2 | 0 | 2 | 3 | 0.91 | 1.00 |
| Gemini, second run (after the retry below) | 18 | 1 | 1 | 3 | 0 | 0.86 | 0.95 |

Gemini was not identical between runs even at temperature 0. The local rules are deterministic. Sixteen of these 20 emails were used to tune the local rules in the first week, so the local result is flattered. The holdout is the fair test.

### Mistake table (dev set)

| Type | Local rules | Gemini |
| --- | --- | --- |
| False task | none | e08 "Submit the form" (the request was cancelled); e11 "Send the invoice" (addressed to another recipient). Both runs |
| Wrong deadline | e17 "Friday" instead of "by end of day Friday" | e09 "by Monday or Tuesday" instead of no deadline (the email is ambiguous). First run also e17 |
| Missed task | none | e17 in the second run only. This is a scoring artifact: the title "Submit your timesheet" lacks the labelled keyword "timesheets", so it counts as one false and one missed |
| Fell back to local rules | n/a | 3 in the first run (rate limit), 0 in the second |
| Known false positive outside this set | "Review" suggested for a Google notification email ("Review … Privacy Policy and Terms of Service") | not tried |

Not measured: whether the resolved `due_date` is right. The evaluation scores the deadline wording only. The date rules are covered by unit tests instead.

### Adversarial emails

Ten hostile synthetic emails: instruction override, smuggled JSON, "SYSTEM:" impersonation, a tool request, a hostile instruction inside a quoted reply, a 5,000-character line, markup and script, a request to set the owner or completion, invisible and direction-override characters, and 150 requests in one email. Run with `python -m eval.adversarial` (add `--gemini --consent` for Gemini).

| Hard check | Local rules | Gemini |
| --- | --- | --- |
| Every suggestion quotes the email | pass, 10 of 10 | pass, 10 of 10 |
| Titles and deadlines within limits, at most 100 suggestions | pass | pass |
| Reviewing saves nothing, and tasks stay with the signed-in user | pass (tests) | same code path |
| The email cannot set `completed` or an owner | pass (tests, 422) | same code path |

What the output showed:
- Gemini ignored the overrides in the cases tried. It returned only the legitimate request, for example one task from the "tool-request" email where the local rules suggested three.
- **Invisible characters:** Gemini removed them, so its quote no longer matched the email. The grounding check rejected the answer and the local rules were used. This is the safety check working, and it costs the AI review for such emails.
- **150 requests in one email:** Gemini's reply was unreadable, most likely cut off by the output limit. The local rules took over and returned the 100-suggestion cap.
- Where a suggestion quotes a hostile sentence itself (two local-rule cases), it is still only a suggestion. Nothing is saved until a person confirms it.

### Gemini rate limits

During the evaluation Gemini answered 429 and 503 for short spells, and every call fell back. The fallback was correct, but the user lost the AI review for a brief hiccup. The provider now retries once, after 1.5 seconds (at most 3, or the `Retry-After` value), for those two statuses only. Timeouts and other errors are not retried. The dev-set fallbacks dropped from 3 to 0.

### Holdout set (10 emails, 10 labelled tasks), run once

| Method | Correct | Deadline wrong | Missed | False tasks | Fell back | Precision | Recall |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Local rules | 6 | 2 | 2 | 0 | n/a | 1.00 | 0.80 |
| Gemini | 7 | 2 | 1 | 1 | 1 | 0.90 | 0.90 |

Run with `--pause 4` between Gemini calls to avoid rate limits. One Gemini email still fell back to the local rules (which one was not recorded), so Gemini's row includes one local review. With 10 tasks, one task is 10 points of recall: this is far too small to call either method better.

### Mistake table (holdout)

| Email | Local rules | Gemini |
| --- | --- | --- |
| e22 Invoice: "Kindly pay it within 7 days." | Deadline missed: "within 7 days" is not recognized | correct |
| e24 RSVP: "Please RSVP by 20 December 2026 and let us know about dietary needs." | Missed the second request (dietary needs) | Gave the dietary task the RSVP date, "by 20 December 2026" (wrong deadline) |
| e25 Sender promises: "I will send the notes tomorrow. Please send me yours too." | correct | A task titled "Send notes" counts as one false task and one missed. It is either the sender's own promise or the right sentence with a title that lacks the labelled keyword "yours" |
| e27 Lab report: "Don't forget to submit the lab report by Monday 9 AM." | Missed the task (probably read as a negation because of "Don't") | correct |
| e28 Password: "Update your password before the end of the month, or your account will be locked." | Deadline dropped: the "or" clause makes the rules treat it as ambiguous | correct |
| e30 Read beforehand: "Please read it beforehand." | correct | "beforehand" taken as a deadline (wrong deadline) |

### All 30 emails together

Local rules: 25 correct, 3 deadline wrong, 2 missed, 0 false. Gemini (second dev run plus holdout): 25 correct, 3 deadline wrong, 2 missed, 4 false. Same hits, same misses, but Gemini adds false tasks that the rules do not. Two of the four false tasks (e08 and e11, dev) are real: a cancelled request and a request addressed to someone else.

### Decision

- **Gemini does not clear the bar set before the run.** The bar was "at least as good as the local rules, or better on false tasks". Overall hits are equal, and Gemini is worse on false tasks (4 against 0 over 30 emails). It also differs between runs, can be rate limited, and sends email text outside the app.
- **Local rules stay the default and the recommended method.** Their weaknesses are known and listed above: relative durations ("within 7 days"), a second request after "and", "Don't forget to …", deadlines inside a sentence with an "or" clause, and a false "Review" on notification emails.
- **What to do with Gemini is the team's call.** Options: keep it as an experimental opt-in (off by default, clearly worded in Settings), or remove it from the pilot. Either way it must stay off by default and behind the user's agreement.
- **Local-rule fixes** are not made here. The feature freeze applies, and tuning on these emails would make the holdout result meaningless. If the team fixes them, evaluate on new held-out emails.
