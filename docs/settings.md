# Settings

Three groups, top to bottom.

| Group | What it holds |
| --- | --- |
| Account | Who is signed in, and Sign out |
| Connections | Gmail (read-only), Google Calendar (read-only), and the separate permission to add events to a Nexora tasks calendar |
| AI and privacy | Two switches, both off by default: "Let Gemini read the emails I review" and "Let Gemini write my Daily briefing summary". Each says what is sent and when. A line under them says what Gemini may be used for right now |
| Your data | Delete my data: removes tasks, disconnects Gmail and Calendar, removes the Nexora tasks calendar, revokes access at Google and signs out everywhere. Also clears both Gemini choices |

Both Gemini choices are saved in the browser, per account, and are sent with each request as the person's consent. Without the matching switch the server never calls Gemini. If the server has no Gemini key, the page says everything stays local.
