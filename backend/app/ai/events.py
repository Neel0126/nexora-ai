"""Read the meeting an email describes: when, where and who. A preview only, never added anywhere.

Needs a date and a time in one sentence next to a meeting word. Location comes from a "Location:" style
line, a named room or a video service name (the link itself is never kept). Participants come from
"With", "Attendees" or "Participants" lines and from the sender.
"""

import re
from datetime import datetime
from email.utils import parseaddr
from zoneinfo import ZoneInfo

from app.ai.extraction import _DATE, _TIME
from app.schemas.email import EventPreview
from app.utils.dates import resolve_deadline

_KIND = re.compile(
    r"\b(interview|meeting|call|review|lunch|dinner|workshop|webinar|demo|session|standup|sync|appointment|"
    r"presentation|class|lecture|briefing|catch-up|catch up)\b", re.I)
_RANGE = re.compile(
    rf"\b(?:from |between )?({_TIME})\s*(?:to|-|–|until|and)\s*({_TIME})\b", re.I)
_AT = re.compile(rf"\b(?:at |@ )?({_TIME})\b", re.I)
_LABEL = re.compile(r"^\s*(?:location|where|venue|place|room)\s*[:\-]\s*(.+?)\s*$", re.I | re.M)
_ROOM = re.compile(r"\b(?:in|at) (?:the )?((?:[A-Z][\w-]*\s){0,3}(?:Room|Hall|Building|Office|Lab|Auditorium)\b(?:\s\w{1,4})?)")
_VIDEO = re.compile(r"\b(Zoom|Google Meet|Microsoft Teams|Teams|Webex)\b", re.I)
_PEOPLE_LINE = re.compile(r"^\s*(?:attendees|participants|invitees|who|guests)\s*[:\-]\s*(.+?)\s*$", re.I | re.M)
_WITH = re.compile(r"\bwith ((?:[A-Z][\w.'-]*(?:\s[A-Z][\w.'-]*)?)(?:(?:,|\sand|,\sand)\s[A-Z][\w.'-]*(?:\s[A-Z][\w.'-]*)?)*)")
_DATE_WORD = re.compile(rf"\b({_DATE})\b", re.I)
MAX_PARTICIPANTS = 10


def _clock(text: str) -> str | None:
    """24-hour HH:MM from "11 AM", "5:30 pm", "17:00", "noon" or "midnight"."""
    t = text.strip().lower()
    if t == "noon":
        return "12:00"
    if t == "midnight":
        return "00:00"
    match = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s?([ap]m)?", t)
    if not match:
        return None
    hour, minute, meridiem = int(match[1]), match[2] or "00", match[3]
    if meridiem:
        hour = hour % 12 + (12 if meridiem == "pm" else 0)
    return f"{hour:02d}:{minute}" if hour < 24 else None


def _people(raw: str) -> list[str]:
    names = re.split(r",|;|\sand\s|&", raw)
    return [" ".join(n.split())[:60] for n in names if n.strip()]


def _participants(body: str, sender: str | None) -> list[str]:
    found: list[str] = []
    for line in _PEOPLE_LINE.findall(body):
        found += _people(line)
    for match in _WITH.findall(body):
        found += _people(match)
    if sender:
        name, address = parseaddr(sender)
        found.append(name.strip() or address)
    unique: list[str] = []
    for person in found:
        person = person.strip(" .")
        if person and person.lower() not in {u.lower() for u in unique}:
            unique.append(person)
    return unique[:MAX_PARTICIPANTS]


def _location(body: str) -> str | None:
    if match := _LABEL.search(body):
        value = match.group(1)
        return None if re.search(r"https?://|www\.", value) else value[:80]
    if match := _ROOM.search(body):
        return " ".join(match.group(1).split())[:80]
    if match := _VIDEO.search(body):
        return match.group(1).title() if match.group(1).islower() else match.group(1)
    return None


def extract_event(
    sentences: list[str], body: str, subject: str | None, sender: str | None,
    arrived: datetime | None, zone: ZoneInfo,
) -> EventPreview | None:
    for sentence in sentences:
        text = " ".join(sentence.split())
        kind, when = _KIND.search(text), _DATE_WORD.search(text)
        if not (kind and when):
            continue
        # The time may sit on the next wrapped line, so look in the date's own sentence first.
        window = text[when.start():]
        rng = _RANGE.search(window)
        if rng:
            start, end = _clock(rng.group(1)), _clock(rng.group(2))
            time_text = rng.group(0).strip()
        elif single := _AT.search(window):
            start, end, time_text = _clock(single.group(1)), None, single.group(0).strip()
        else:
            continue
        if not start:
            continue
        resolved = resolve_deadline(when.group(1), arrived, zone)
        title = " ".join((subject or "").split())[:120] or text[:80]
        return EventPreview(
            title=title, date=resolved.isoformat() if resolved else None, start_time=start, end_time=end,
            time_text=time_text, location=_location(body), participants=_participants(body, sender),
            source_sentence=sentence,
        )
    return None
