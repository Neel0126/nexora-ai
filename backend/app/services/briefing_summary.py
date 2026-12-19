"""The morning summary, written by plain rules from data the user already has.

No AI model is involved, so nothing leaves the app and the numbers cannot be invented.
Event and task titles are untrusted text. They are copied in unchanged and only displayed.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from app.schemas.briefing import BriefingSummary, CalendarEventSummary, FreeSlot
from app.schemas.task import TaskRead

FOCUS_LIMIT = 3


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def _clock(iso: str, zone: ZoneInfo) -> str:
    return datetime.fromisoformat(iso).astimezone(zone).strftime("%H:%M")


def _length(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    return " ".join(part for part in (f"{hours} h" if hours else "", f"{rest} min" if rest else "") if part)


def next_event(events: list[CalendarEventSummary], zone: ZoneInfo, now: datetime) -> CalendarEventSummary | None:
    """The first timed event that has not ended yet."""
    upcoming: list[tuple[datetime, CalendarEventSummary]] = []
    for event in events:
        if event.is_all_day:
            continue
        try:
            begins, ends = datetime.fromisoformat(event.start_iso), datetime.fromisoformat(event.end_iso)
        except ValueError:
            continue
        if ends > now:
            upcoming.append((begins, event))
    return min(upcoming, key=lambda pair: pair[0])[1] if upcoming else None


def summarize(
    events: list[CalendarEventSummary], slots: list[FreeSlot], overdue: list[TaskRead],
    due_today: list[TaskRead], needs_date: list[TaskRead], has_calendar: bool, zone: ZoneInfo, now: datetime,
    planned: list[TaskRead] | None = None,
) -> BriefingSummary:
    lines: list[str] = []
    upcoming = next_event(events, zone, now) if has_calendar else None
    best = max(slots, key=lambda slot: slot.minutes) if slots else None
    if has_calendar:
        if events:
            line = f"{_plural(len(events), 'event')} today."
            if upcoming:
                line += f" Next: {upcoming.title} at {_clock(upcoming.start_iso, zone)}."
            lines.append(line)
        else:
            lines.append("No events today.")
        if best:
            lines.append(
                f"Longest free time: {_clock(best.start_iso, zone)}–{_clock(best.end_iso, zone)} ({_length(best.minutes)})."
            )
    if planned:
        shown = ", ".join(f"{task.title} at {_clock(task.scheduled_start or '', zone)}" for task in planned[:FOCUS_LIMIT])
        more = len(planned) - FOCUS_LIMIT
        lines.append(f"Planned today: {shown}" + (f" and {more} more." if more > 0 else "."))
    focus = [*overdue, *due_today][:FOCUS_LIMIT]
    if focus:
        marks = {task.id: "overdue" for task in overdue}
        lines.append("Focus: " + ", ".join(
            f"{task.title} ({marks.get(task.id, 'due today')})" for task in focus) + ".")
    else:
        lines.append("Nothing is due today or overdue.")
    extra = len(overdue) + len(due_today) - len(focus)
    if extra > 0:
        lines.append(f"{_plural(extra, 'more task')} due or overdue.")
    if needs_date:
        verb = "needs" if len(needs_date) == 1 else "need"
        lines.append(f"{_plural(len(needs_date), 'task')} still {verb} a date.")
    return BriefingSummary(lines=lines, next_event=upcoming, best_slot=best, focus=focus)
