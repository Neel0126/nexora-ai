"""Free time between calendar events."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.schemas.briefing import CalendarEventSummary, FreeSlot

WORK_START, WORK_END = time(9, 0), time(18, 0)
MIN_SLOT_MINUTES = 30


def free_slots(
    events: list[CalendarEventSummary], day: date, zone: ZoneInfo, now: datetime | None = None,
) -> list[FreeSlot]:
    """Gaps of at least 30 minutes between 09:00 and 18:00 that no timed event covers.

    All-day events do not block time. When the day is today, time already past is not offered.
    """
    start = datetime.combine(day, WORK_START, zone)
    end = datetime.combine(day, WORK_END, zone)
    if now is not None and now.astimezone(zone).date() == day:
        start = max(start, now.astimezone(zone).replace(second=0, microsecond=0))
    busy: list[tuple[datetime, datetime]] = []
    for event in events:
        if event.is_all_day:
            continue
        try:
            busy.append((datetime.fromisoformat(event.start_iso).astimezone(zone),
                         datetime.fromisoformat(event.end_iso).astimezone(zone)))
        except ValueError:
            continue
    slots: list[FreeSlot] = []
    cursor = start
    for begins, ends in sorted(busy):
        if begins > cursor:
            _add(slots, cursor, min(begins, end))
        cursor = max(cursor, ends)
        if cursor >= end:
            break
    if cursor < end:
        _add(slots, cursor, end)
    return slots


def _add(slots: list[FreeSlot], begins: datetime, ends: datetime) -> None:
    minutes = int((ends - begins) / timedelta(minutes=1))
    if minutes >= MIN_SLOT_MINUTES:
        slots.append(FreeSlot(start_iso=begins.isoformat(), end_iso=ends.isoformat(), minutes=minutes))
