# Daily briefing

One page that answers "what does today look like". It reads the same tasks and calendar as the rest of the app.

## What is on the page

| Part | What it shows |
| --- | --- |
| At a glance | A short summary written by plain rules: events, planned tasks, what is overdue or due, tasks still needing a date |
| Your day | Today's Google Calendar events and the tasks planned for today in one list, all-day first, then by start time. A planned task that was added to Google is listed once, as the task |
| Overdue, Due today, Needs a date | Task groups with the usual controls. A group with nothing in it is hidden |
| Planned today | Planned tasks that are not overdue or due today, so their time can be changed here |
| Later, no exact date | Open tasks with deadline wording such as "next week" but no exact date |

A task with a planned time never counts as "needs a date".

Free time is not a card on this page. The longest free gap appears in the summary, and "Set a time" on a task suggests free gaps.

## Optional Gemini summary

The "Write with Gemini" button asks Gemini to write a short paragraph about the day.

- Nothing is sent until the person agrees. The first time the page opens it shows the agreement and what is sent, and waits.
- When Gemini is on, "At a glance" shows only Gemini's text. The simple rule-based summary shows while Gemini is off, if Gemini fails, or after "Show the simple summary".
- After that agreement the summary is written automatically each time the page opens, once per open. Ticking or editing a task later clears it, and the button writes it again. Nothing runs in the background.
- If the server has no Gemini set up, the whole block is hidden.
- Settings > AI and privacy has a switch for it, next to the one for email review, so both choices are in one place and either can be turned off there.
- The agreement lists what is sent. The choice is saved in this browser for that account, separately from the email-review choice because different data is sent. "Stop allowing Gemini" and "Delete my data" both clear it.
- Sent: titles and times of today's events, the title, due date and a status (overdue, due today, planned today, upcoming, needs a date, no deadline) of every open task, and the longest free gap. The status is worked out by the server from the dates, so Gemini does not guess it. Not sent: email text, task source sentences, ids, the person's name or email address. Nothing is stored.
- Titles are untrusted text. The prompt says to ignore instructions inside them, and Gemini has no tools.
- The answer is checked before it is shown: it must be one plain paragraph of at most 900 characters with no links or markup. Anything else, or any error, keeps the local summary and says so.
- The server must have `REVIEW_PROVIDER=gemini` and `GEMINI_API_KEY`. Without them the page says Gemini is not set up.
