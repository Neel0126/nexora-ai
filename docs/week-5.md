# A usable private task list

## What changed

- **Dates.** A deadline phrase is resolved to a real date relative to when the message arrived, in the user's time zone. The review request takes optional `received_at` and `time_zone`; the app sends the inbox message's arrival time and the browser's zone. The original wording is always kept in `deadline_text`; the resolved day is `due_date` (`YYYY-MM-DD`).
- **Clear phrases resolve**: today, tomorrow, a bare weekday or "this Saturday" (the next such day), ISO dates, "25 December 2026", "December 25", with or without a time ("by Thursday 5 PM").
- **Unclear phrases stay unset** and show "date not set": "next Friday", the same weekday as arrival, a time with no day, a weekday that does not match its date, impossible dates, and phrases with competing dates. The user can set the date in Edit.
- **Task list.** Edit (title, due date, wording), Delete with a confirmation, complete, and an arrow that shows the source sentence, with "Open the message" for tasks that came from an inbox message.
- **Settings.** Gmail connect and disconnect, an explanation of what leaves the app, a per-account switch for external AI (off by default), and "Delete my data" with a confirmation.
- **Account deletion.** `DELETE /api/v1/account/data` removes the user's tasks, deletes and revokes the Gmail token, ends every session of that user and clears the cookie. Local data goes first, so access ends even if Google cannot be reached.

## External AI

Reviews run with local rules unless the user turns on "Let Gemini read the emails I review" in Settings. The choice is stored in the browser for that account and is sent per request as `external_processing_consent`. Without it, the server never calls Gemini (`fallback_reason: consent_required`). Deleting the account data also clears the choice.

## Isolation

Every task query includes the signed-in user's ID. The tests cover a second account trying to read, update and delete the first account's task with its known ID (404), and show that deleting one account's data leaves the other's tasks alone.

## Demo checks (all covered by tests, and tried by hand in the browser with a synthetic user)

| Demo | Result |
| --- | --- |
| Message received yesterday says "tomorrow" | Proposes today (`2026-12-19` for a message from the 18th) |
| Unclear deadline ("by next Friday") | `due_date` stays null, wording kept, user can set it |
| Second account, direct request with a known task ID | 404 for read-by-list, update and delete |
| Delete my data | Tasks removed from memory and MongoDB, token removed, sessions ended |

## Storage notes

`due_date` is optional in the MongoDB validator because older documents do not have it. A test removes the field from a stored task and checks it still loads and updates.

## Not done / known limits

- The second team member has not reproduced these demos.
- Real-account checks still to do by hand: Delete my data with a connected Gmail (revoke at Google), and a second real Google account.
- Sessions and Gmail tokens are still in memory, so everyone signs in again after a server restart.
- Fixture messages have a fixed arrival time of their own; pasted text uses "now".
