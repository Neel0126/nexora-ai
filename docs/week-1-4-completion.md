# Weeks 1 to 4: completion notes

The Week 1 to 4 plan had gaps. An audit of the code found only one of them partly built: **Reject** existed, but only in the browser, so it was forgotten on reload and nothing else could see it. Everything else below is new. All of it follows the standing rules: local rules only unless the person allows Gemini, nothing saved until the person says so, no email text stored, and synthetic test emails only. The 10 holdout emails were not touched.

## Week 1: full browser walkthrough

Repeated end to end on 20 December 2026 against a separate API on port 8001 (the app already running on 8000 was left alone), as the synthetic user `test1@nexora.test`, using a production build served by the API.

| Step | Result |
| --- | --- |
| Sign in as a test user | Opened on Daily briefing with sample events, labelled as samples |
| Inbox, open the sample internship email | Summary, an **Event in this email** preview (Fri 15 Jan, 11:00–12:00, from Riya Kapoor, "Preview only") and two suggestions with category and urgency badges |
| Reject one suggestion, open another message, come back | It was still rejected (saved on the server) |
| Add the other suggestion | "1 task added", the nav count went to 1 |
| Paste "could we do Thursday for the interview availability?" | No new task and no date change. The saved Wednesday stayed |
| Paste "the deadline for the interview availability has moved to Monday" | One **This email changes a date** card, both sentences side by side. Accepting changed the task to Monday |
| Calendar list: change a badge, **Break into steps**, untick a step, save | Category saved. Two steps saved in order, with "After:" lines and effort |
| Add three synthetic tasks due today (one with a 3 h step, one already finished) and press **Plan my day** | 3 h 30 min of work, 2 h 30 min free, "1 h short". The finished task and the rejected suggestion were left out. The 3 h task was listed under "Does not fit today" with the reason |
| Settings: switch the email-review option on and off | Both changes appeared in **Activity history** as consent events. No email text appears anywhere in the list |
| Phone width (375 px) on the briefing with a plan | No horizontal scroll |

Not covered: real Google sign-in, Gmail, real Calendar, MongoDB and Gemini (none are configured here), a screen reader and a slow-network simulation.

## Week 2: audit events, labels

**Activity events** (`backend/app/services/audit.py`). Every event is a kind plus a few plain facts, and the recorder drops anything outside an allowed list of keys, so a caller cannot add an email body, a sentence, a token or a cookie by mistake. Recorded: inbox list read (count), message opened (id only), email reviewed (counts and method), AI consent switched on or off (Settings and the briefing), Gemini used, plan made, task added, changed (field names, never values) or deleted, suggestion rejected or the rejection taken back, steps saved, and Gmail, Calendar or event-adding disconnected. Task events carry the task title the person chose, cut to 80 characters. Events live in memory (500 per person) and are removed by **Delete my data**.

**Labels.** Each suggestion and task has a `category` (career, education, finance, work, promotions or uncertain) and an `urgency` (high, medium, low or uncertain), worked out by local rules in `backend/app/ai/classification.py`. Words in the title count double. A tie or no match is **uncertain**, never a guess. Urgency comes from the date (overdue, today or tomorrow is high, within a week is medium, later is low) or words such as "today" and "ASAP". Both badges are menus: change them before adding a task or any time after. A label the person chose is kept as sent.

## Week 3: reject, changed dates, history, steps

- **Reject** is saved on the server (`POST /suggestions/reject`, `/unreject`). Reopening the email shows it rejected, and adding it later counts as changing your mind. A rejection stores the suggestion's identity and a short title only.
- **Changed dates.** A later email is checked against your open tasks that have a date. "The deadline for the slides has moved to Thursday" is a definite change and produces **one** offer, shown beside the task's own source sentence. "Could we do Thursday?", "maybe", "how about", "or" and any question are never treated as changes, so the confirmed date stays. A change is matched to a task by shared words, and a tie or weak match offers nothing. Accepting is an ordinary update, and the sentence is not also offered as a new task.
- **Activity history** is a section in Settings, listing the events above, newest first.
- **Steps.** **Break into steps** suggests 3 or 4 ordered steps from the task's opening verb, each with a rough effort and what it waits for. You tick the ones you want, and only those are saved. A step cannot be ticked until the steps it waits for are done. Unticking one unticks what depended on it. Nothing is saved until you press Save.

## Week 4: workload, event preview, Plan my day

- **Shortfall math** (`backend/app/utils/capacity.py`). Today's work is overdue tasks, tasks due today and tasks given a time today. A task's effort is the sum of its unfinished steps, else the length of its time block, else 30 minutes. Free time is the working day (09:00–18:00, from now if it is today) minus calendar events, counting gaps of 30 minutes or more. Work minus free time, when positive, is the shortfall: 3 h of work in 2 free hours is "1 h short". With no calendar connected the whole working day counts and the page says so. The briefing now carries `workload` and `conflicts` (a planned block overlapping an event or another block, reported once per pair).
- **Event preview.** An email with a meeting word, a date and a time in one sentence shows when, where (a "Location:" line, a named room, or a video service's name, never its link) and who (attendees lines, "with …" and the sender). It is a preview: nothing is added to any calendar and nothing is stored.
- **Plan my day** (`POST /briefing/plan`). Events and time blocks you set stay where they are. Overdue work, then work due today, is placed whole into the first free gap that holds it. What does not fit is listed with the reason, never hidden. The page shows when it was made, a Refresh button, a note if your tasks changed since, a link on every line (to the task or the source email), and warnings when the calendar is unavailable, needs reconnecting or is not connected. Completed and rejected tasks are excluded before anything is calculated, in the briefing as well. The opening paragraph is a fixed template. Gemini writes it only when the server has it and you allowed it for the daily summary. Any failure keeps the template.

## Known limits

- The activity history and rejections are kept in memory, so they clear when the server restarts, even when tasks are in MongoDB.
- A change of date needs words in common with the saved task. An email that says only "the deadline moved to Thursday" offers nothing.
- Urgency is set when a task is added and does not move as time passes. Change it if it is stale.
- Effort numbers are rough templates, not measurements.
- The event preview reads one language (English) and one meeting per email.
- Plan my day does not split a task across two free gaps.
