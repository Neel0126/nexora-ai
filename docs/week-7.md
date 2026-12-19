# Daily briefing and feature freeze

## Daily briefing

The Today tab starts with "Your briefing": three or four short sentences built by plain rules from the tasks and calendar the user already has. No AI model is involved, so nothing leaves the app and the numbers cannot be invented.

Example for a test user:

- 3 events today. Next: Design review (sample) at 14:00.
- Longest free time: 15:30–18:00 (2 h 30 min).
- Focus: Pay lab fee (overdue), Submit report (due today).
- 1 task still needs a date.

Rules:

- **Next event**: the first timed event that has not ended. One that is in progress counts. All-day events are never "next".
- **Longest free time**: the biggest gap from the free-time calculation. Not shown when no gap is left.
- **Focus**: up to 3 open tasks, overdue first, then due today. Any others are counted ("2 more tasks due or overdue").
- **Needs a date**: counts open tasks with no date and no deadline.
- **No calendar** (not connected, expired, or down): no event or free-time lines, and no invented events. The tasks lines still appear.
- Titles are copied in unchanged and displayed as text. A title that looks like an instruction is just text.

The response has a new `summary` object: `lines`, `next_event`, `best_slot`, `focus`. An older server without it falls back to the headline.

## Why no Gemini summary

The plan allows an optional external summary only with the user's agreement. It would add the risk of wrong or made-up statements about the user's day and send task titles outside the app, for no gain over the rules. It was left out. Nothing prevents adding it later behind the existing Settings opt-in.

## Freeze

See [feature-freeze.md](feature-freeze.md): what is in scope, what is out on purpose, the known limits, and the checklist before the freeze is final. `bash check.sh` runs every automated check.

## Checks

| Check | Result |
| --- | --- |
| Full summary, next event skipping ended events, meeting in progress | tests pass |
| Focus cap and "more tasks" count, completed tasks left out | tests pass |
| No calendar or expired calendar: no event lines | tests pass |
| Singular and plural wording ("1 task still needs", "2 tasks still need") | tests pass (a wording bug was found and fixed) |
| Another user's tasks never appear | test passes |
| Instruction-like titles stay plain text | test passes |
| Briefing card in the browser with a synthetic user | tried by hand |

## Not done

- Real Google test (see the freeze checklist).
- The teammate review.
