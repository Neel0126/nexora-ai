# Scheduling tasks and adding them to Google Calendar

This is a deliberate change to the original plan. The plan's data boundary said "keep email sending and calendar changes disabled", and listed "editable email drafts and scheduling with explicit approval" as work after the first release. It was built on request. The boundary is kept in a narrower form, described below.

## What a person can do

1. **Set a time for a task.** In Daily briefing every open task has "Set a time" (day, from, to), with free gaps from today's calendar offered as quick picks. The time is saved with the task inside Nexora. Nothing goes to Google. Change it or remove it at any time. Tasks planned for today are listed in "Planned today" and take that time out of "Free time".
2. **Put it on Google Calendar (optional).** In Settings, "Allow adding events" asks Google for one extra permission. After that each scheduled task shows "Add to Google Calendar". Nothing is added until that button is pressed. Pressing it again after a change updates the same event. "Remove from Google Calendar" deletes the event and keeps the task and its time.
3. **Turn it off.** "Turn off" in Settings revokes the permission. Events already added stay where they are until the person removes them.

## What is limited

- The permission is `calendar.app.created`. Google restricts it to calendars that the app itself created. Nexora cannot read, list or change the person's own calendars through it. It is never requested at sign-in.
- Events are added to a separate calendar named **Nexora tasks**. Nexora creates it on the first event.
- An event holds the task title and its time. The email, the source sentence and the sender are never sent. No attendees, no invitations.
- Only a button press by the signed-in person starts a write. Email text and calendar text cannot start one. Nexora has no code path from email content to a calendar call.
- A time block of 5 minutes to 12 hours is accepted. The client cannot set an event id.
- Moving a task that is already on Google Calendar moves its event. Clearing the time of such a task is refused until the event is removed.
- Deleting a task removes its event if possible. If Google cannot be reached the task is still deleted, and the event can be removed in Google Calendar.
- "Delete my data" deletes the whole Nexora tasks calendar first, then revokes the permission.
- Test users in dev mode get a labelled sample calendar. Nothing is sent to Google.

## API

| Request | Result |
| --- | --- |
| PATCH /tasks/{id} with scheduled_start and scheduled_end | Sets or (both null) clears the time block. 409 `remove_from_calendar_first` if an event exists |
| PUT /tasks/{id}/calendar?time_zone=Zone/Name | Adds or updates the event. 409 `schedule_required`, `calendar_write_not_connected` or `calendar_reconnect_required`. 502 `calendar_unavailable` |
| DELETE /tasks/{id}/calendar | Removes the event and keeps the task |
| GET /auth/calendar-write/status | `available`, `connected`, `scope`, `sample` |
| GET /auth/calendar-write/connect | Sends a signed-in Google user to Google for this one permission |
| POST /auth/calendar-write/disconnect | Deletes the stored token and revokes it at Google |
| GET /briefing/today | Also returns `scheduled`, the open tasks planned for that day |

## Before using it with real Google

- On the Google Cloud consent screen add the scope `https://www.googleapis.com/auth/calendar.app.created`. The Calendar API must be enabled.
- Hand test with an approved test account: allow, add, change the time, remove, turn off, then "Delete my data" and confirm the Nexora tasks calendar is gone. The automated tests use a mock of Google, so the real calls have not been exercised.
