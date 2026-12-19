# Today view with Google Calendar

## What changed

- **Calendar connection (read-only).** A separate "Connect Calendar" step in Settings, like Gmail. It requests only `calendar.readonly`, with offline access, and does not combine with the Gmail grant (`include_granted_scopes` is not sent), so Calendar can be disconnected on its own. The refresh token is encrypted in the same token store, in its own slot per service, with the owner and the service sealed inside the ciphertext. A Gmail token cannot be read as a Calendar token, or the reverse.
- **Disconnect and revoke.** `POST /auth/calendar/disconnect` removes the local token first, then asks Google to revoke it. Delete my data now does this for Calendar as well as Gmail.
- **Reads only what the view needs.** One GET for the primary calendar, for one local day (midnight to midnight in the user's time zone), asking Google for just `id, status, summary, start, end`. No description, attendees, links or locations. Cancelled events are dropped. Titles are trimmed to 200 characters and are only displayed, never acted on.
- **Today view.** A new Today tab: the day's schedule, free time, and the user's open tasks in three groups: Overdue, Due today, Needs a date. Each task appears once. Edit, complete and delete work here too.
- **Free time.** Gaps of 30 minutes or more between 09:00 and 18:00 that no timed event covers. All-day events do not block time. For today, time that has already passed is not offered.
- **A Calendar problem never hides the tasks.** `calendar_status` says what is true: `connected`, `sample`, `not_connected`, `reconnect_required` or `unavailable`. Expired permission shows "Reconnect in Settings"; an outage says Calendar could not be reached.
- **Sample events for test users only.** In development with the synthetic test users, the view shows three events labelled "(sample)" and a banner saying they are not a real calendar. A real Google user who has not connected sees no events, never fake ones.

## Endpoints

| Method and path | What it does |
| --- | --- |
| GET /auth/calendar/status | `available`, `connected`, `scope`, `sample` |
| GET /auth/calendar/connect | Sends a signed-in Google user to Google for Calendar read-only |
| POST /auth/calendar/disconnect | Deletes the token, asks Google to revoke it. `{connected, revoked}` |
| GET /calendar/events | Events for `local_date` and `time_zone`. 503 if no calendar, 409 `calendar_reconnect_required`, 502 `calendar_unavailable` |
| GET /briefing/today | Adds `time_zone` query, and returns `calendar_status`, `free_slots`, `overdue`, `due_today`, `needs_date` next to the existing fields |
| GET /account/summary | Adds `calendar_connected` |
| DELETE /account/data | Adds `calendar_disconnected` and `calendar_revoked` |

## Data boundary

The read client only makes GET requests (a test checks the method) and requests no write scope. Adding task events is a separate, later feature with its own permission, see `docs/scheduling.md`. Calendar titles are untrusted text, like email. Nothing from the calendar goes to an external AI model. Real Google testing uses the approved test accounts only.

## Before using a real calendar

In the Google Cloud project: enable the **Google Calendar API**, and add the `.../auth/calendar.readonly` scope to the OAuth consent screen. The test users you already added can then connect Calendar.

## Checks

| Check | Result |
| --- | --- |
| Free time: gaps, overlaps, short gaps, all-day, time already past, another zone | tests pass |
| Calendar client: day window in the user's zone, only needed fields, read-only GET | tests pass |
| Expired permission: token forgotten, tasks still shown, "reconnect" | tests pass |
| Outage, 403, 429, 5xx, non-JSON and wrong-shape replies: "unavailable", never a crash | tests pass |
| Wrong scope, wrong Google account, no refresh token: refused | tests pass |
| Disconnect Calendar leaves Gmail connected | test passes |
| Second account never sees the first account's calendar | test passes |
| Delete my data revokes Calendar and Gmail | test passes |
| Today page with a synthetic user in the browser: schedule, free time, groups, complete a task | tried by hand |

## Not done / known limits

- Not tried against a real Google Calendar yet. That needs the Calendar API enabled and a real sign-in.
- Whether revoking the Calendar token at Google leaves the Gmail grant working has not been checked with real Google. The tokens are separate and the grants are requested separately, so it should. Check Gmail after disconnecting Calendar.
- Only the primary calendar is read. Working hours (09:00–18:00) and the 30-minute minimum are fixed.
- Sessions and tokens are still in memory, so everyone signs in and reconnects after a restart.
- The second team member has not reproduced these demos.
