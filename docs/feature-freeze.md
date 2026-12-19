# Feature freeze

From the commit tagged `feature-freeze`, no new features are added. Only bug fixes, tests, documentation, the evaluation and deployment work are allowed.

## In scope (built and tested)

| Area | What it does |
| --- | --- |
| Sign-in | Google sign-in for approved test users, server-side sessions, synthetic dev users |
| Email review | Paste or inbox message to suggested tasks, with source sentence, local rules, optional Gemini with consent and fallback |
| Gmail | Read-only connect, encrypted token, disconnect and revoke, clean message text |
| Tasks | Edit, confirm, reject, complete, delete, one task per suggestion per owner, MongoDB or memory |
| Dates | Clear phrases resolve to a due date relative to arrival and time zone, unclear ones stay unset |
| Calendar | Read-only connect, encrypted token, disconnect and revoke, one day of events |
| Today | Rule-written briefing, schedule, free time, overdue, due today, needs a date |
| Settings | Gmail and Calendar connections, external AI opt-in (off by default), delete my data |

## Out of scope on purpose

- Sending email, replying, or changing any mail.
- Creating, changing or deleting calendar events.
- Any AI model reading calendar data, or any use of AI to write the briefing.
- Acting on instructions found in an email, a task title or an event title. They are text only.
- Real (non-test) accounts and real mail, until the pilot.

## Known limits to carry forward

| Limit | Plan |
| --- | --- |
| Sessions and tokens survive a restart only with MongoDB, and tokens only with the same `TOKEN_ENCRYPTION_KEY`. In memory mode everyone signs in again | Done for MongoDB (see week-8.md) |
| Local rules suggest a task for some notification emails (for example "Review … Privacy Policy") | Count it in the evaluation mistake table |
| Working hours for free time are fixed at 09:00–18:00, minimum gap 30 minutes | Accept |
| Only the primary calendar is read | Accept |
| Pasted text has no arrival time, so "tomorrow" means tomorrow from now | Accept |
| Local rules miss relative durations, a second request after "and", "Don't forget to …", and deadlines next to an "or" clause | Listed in week-8.md. Not fixed, so the holdout result stays valid |

## Before the freeze is final

- [ ] A teammate reproduces each demo from a clean clone and signs the review.
- [ ] Real Google test with an approved account: Connect Gmail, Connect Calendar, Today shows the real day, Disconnect Calendar leaves Gmail working, Delete my data revokes both (Nexora gone from myaccount.google.com/permissions).
- [ ] Second approved Google account cannot see the first account's tasks.
- [ ] `bash check.sh` passes on the frozen commit.
- [ ] Google Cloud project has the Calendar API enabled and the Gmail and Calendar read-only scopes on the consent screen.

## How to check

```bash
bash check.sh
```
