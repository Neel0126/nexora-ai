"""An optional Gemini-written summary of the day.

It runs only when the person has agreed (Settings) and presses the button. What is sent is listed in
build_payload: titles, due dates and times of today's events and open tasks. No email text, no task source
sentences and no ids are sent, and nothing is stored. The answer is checked before it is shown. A refusal,
a failure or a bad answer falls back to the local summary, so the page never depends on the model.
"""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from app.ai.prompts.briefing import BRIEFING_RESPONSE_SCHEMA, BRIEFING_SYSTEM_PROMPT
from app.ai.providers.gemini import GeminiError, GeminiProvider
from app.schemas.briefing import BriefingResponse

TITLE_LIMIT = 120
MAX_EVENTS = 30
MAX_TASKS = 25
MAX_ANSWER = 900
_URL = re.compile(r"https?://|www\.|<[a-z/]", re.IGNORECASE)


def _title(text: str) -> str:
    return " ".join(str(text).split())[:TITLE_LIMIT]


def _clock(iso: str, zone: ZoneInfo) -> str:
    try:
        return datetime.fromisoformat(iso).astimezone(zone).strftime("%H:%M")
    except ValueError:
        return ""


def build_payload(briefing: BriefingResponse, zone: ZoneInfo) -> dict:
    """The only data that leaves the app for the daily summary."""
    def task(item, status: str) -> dict:
        entry = {"title": _title(item.title), "status": status}
        if item.due_date:
            entry["due"] = item.due_date
        elif item.deadline_text:
            entry["deadline_wording"] = _title(item.deadline_text)
        if item.scheduled_start and item.scheduled_end:
            entry["planned"] = f"{_clock(item.scheduled_start, zone)}-{_clock(item.scheduled_end, zone)}"
        return entry

    tasks = (
        [task(t, "overdue") for t in briefing.overdue]
        + [task(t, "due today") for t in briefing.due_today]
        + [task(t, "planned today") for t in briefing.scheduled]
        + [task(t, "needs a date") for t in briefing.needs_date]
    )
    seen: set[str] = set()
    unique = [entry for entry in tasks if not (entry["title"] + entry["status"] in seen or seen.add(entry["title"] + entry["status"]))]
    best = briefing.summary.best_slot
    return {
        "date": briefing.local_date.isoformat(),
        "events": [
            {"title": _title(e.title), "all_day": e.is_all_day,
             **({} if e.is_all_day else {"start": _clock(e.start_iso, zone), "end": _clock(e.end_iso, zone)})}
            for e in briefing.events[:MAX_EVENTS]
        ],
        "tasks": unique[:MAX_TASKS],
        "longest_free_gap": (
            {"start": _clock(best.start_iso, zone), "end": _clock(best.end_iso, zone), "minutes": best.minutes} if best else None
        ),
    }


def clean_answer(raw: object) -> str | None:
    """The text to show, or None if the answer is not a plain short paragraph."""
    text = raw.get("summary") if isinstance(raw, dict) else None
    if not isinstance(text, str):
        return None
    text = " ".join(text.split())
    if not text or len(text) > MAX_ANSWER or _URL.search(text):
        return None
    return text


def gemini_summary(provider: GeminiProvider, briefing: BriefingResponse, zone: ZoneInfo) -> str:
    """Raises GeminiError when the model cannot answer or the answer is unusable."""
    answer = clean_answer(provider.write_json(BRIEFING_SYSTEM_PROMPT, build_payload(briefing, zone), BRIEFING_RESPONSE_SCHEMA))
    if answer is None:
        raise GeminiError("unusable_answer")
    return answer
