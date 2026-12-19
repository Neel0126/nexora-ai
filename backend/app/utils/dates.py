"""Turn a deadline phrase into a calendar date, relative to when the message arrived.

Only clear phrases resolve. Anything ambiguous returns None so the date stays unset and the
user can confirm it ("next Friday", a bare weekday on the same weekday as arrival, a time with
no day, impossible dates). The original phrase is always kept by the caller.
"""

from datetime import date, datetime, timedelta
import re
from zoneinfo import ZoneInfo

DEFAULT_TIME_ZONE = "Asia/Kolkata"

_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december"]
_LEAD = re.compile(r"^(?:by|before|due|until)\s+", re.I)
_TIME_TAIL = re.compile(
    r",?\s+(?:at\s+)?(?:(?:1[0-2]|0?[1-9])(?::[0-5]\d)?\s?[ap]m|(?:[01]?\d|2[0-3]):[0-5]\d|noon|midnight)"
    r"(?:\s+(?:UTC|GMT|IST|PST|PDT|EST|EDT|CET|CEST))?$", re.I)
_WEEKDAY_FULL = re.compile(
    rf"^(?P<kind>this\s+|next\s+)?(?P<day>{'|'.join(_WEEKDAYS)})(?:,\s*(?P<explicit>.+))?$", re.I)
_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_DAY_MONTH = re.compile(rf"^(\d{{1,2}})(?:st|nd|rd|th)?\s+({'|'.join(_MONTHS)})(?:\s+(\d{{4}}))?$", re.I)
_MONTH_DAY = re.compile(rf"^({'|'.join(_MONTHS)})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?$", re.I)


def local_today(received_at: datetime | None, zone: ZoneInfo) -> date:
    """The calendar day the message arrived, as the user saw it. Naive times are taken as local."""
    if received_at is None:
        return datetime.now(zone).date()
    if received_at.tzinfo is None:
        return received_at.date()
    return received_at.astimezone(zone).date()


def _calendar(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _named_date(year_text: str | None, month: int, day: int, today: date) -> date | None:
    if year_text:
        return _calendar(int(year_text), month, day)
    found = _calendar(today.year, month, day)
    if found and found < today:
        found = _calendar(today.year + 1, month, day)
    return found


def _explicit(text: str, today: date) -> date | None:
    text = text.strip().rstrip(".")
    if match := _ISO.match(text):
        return _calendar(*(int(part) for part in match.groups()))
    if match := _DAY_MONTH.match(text):
        day, month, year = match.groups()
        return _named_date(year, _MONTHS.index(month.lower()) + 1, int(day), today)
    if match := _MONTH_DAY.match(text):
        month, day, year = match.groups()
        return _named_date(year, _MONTHS.index(month.lower()) + 1, int(day), today)
    return None


def resolve_deadline(text: str | None, received_at: datetime | None, zone: ZoneInfo) -> date | None:
    if not text:
        return None
    today = local_today(received_at, zone)
    phrase = _TIME_TAIL.sub("", _LEAD.sub("", text.strip())).strip().rstrip(".")
    lowered = phrase.lower()
    if lowered == "today":
        return today
    if lowered == "tomorrow":
        return today + timedelta(days=1)
    if match := _WEEKDAY_FULL.match(phrase):
        target = _WEEKDAYS.index(match["day"].lower())
        if match["explicit"]:
            found = _explicit(match["explicit"], today)
            return found if found and found.weekday() == target else None  # a wrong weekday is unclear
        if (match["kind"] or "").strip().lower() == "next":
            return None  # "next Friday" means different days to different people
        ahead = (target - today.weekday()) % 7
        return today + timedelta(days=ahead) if ahead else None  # the same weekday is ambiguous
    return _explicit(phrase, today)
