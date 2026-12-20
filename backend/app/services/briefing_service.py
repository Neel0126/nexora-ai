"""The Today view: the day's calendar events, free time and the user's tasks grouped by urgency.

A Calendar failure never hides the tasks. The response says what went wrong in calendar_status.
"""

from datetime import date, datetime
from typing import Protocol
from zoneinfo import ZoneInfo

from app.ai.prioritization import prioritize_tasks
from app.integrations.google_calendar import CalendarReconnectRequired, CalendarUnavailable
from app.schemas.briefing import BriefingResponse, CalendarEventSummary, CalendarStatus
from app.services.briefing_summary import summarize
from app.utils.capacity import find_conflicts, workload as compute_workload
from app.services.task_service import TaskService
from app.utils.dates import DEFAULT_TIME_ZONE
from app.utils.schedule import free_slots


class CalendarSource(Protocol):
    source: str

    def list_events_for_day(self, local_date: date, zone: ZoneInfo) -> list[CalendarEventSummary]: ...


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def _scheduled_today(tasks, local_date: date, zone: ZoneInfo):
    """Open tasks whose time block starts on this local day, earliest first."""
    found = []
    for task in tasks:
        if not (task.scheduled_start and task.scheduled_end):
            continue
        try:
            start = datetime.fromisoformat(task.scheduled_start).astimezone(zone)
            datetime.fromisoformat(task.scheduled_end)
        except ValueError:
            continue
        if start.date() == local_date:
            found.append((start, task))
    return [task for _, task in sorted(found, key=lambda pair: pair[0])]


class BriefingService:
    def __init__(self, task_service: TaskService, rejections=None) -> None:
        self._task_service = task_service
        self._rejections = rejections

    def build_briefing(
        self, local_date: date, user_id: str, calendar: CalendarSource | None = None,
        zone: ZoneInfo | None = None, now: datetime | None = None,
    ) -> BriefingResponse:
        zone = zone or ZoneInfo(DEFAULT_TIME_ZONE)
        tasks = self._task_service.list_tasks(user_id)
        if self._rejections is not None:
            # A rejected suggestion never counts toward the day, even if a task for it exists.
            tasks = [t for t in tasks if not self._rejections.is_rejected(
                user_id, t.source_type, t.source_message_id, t.suggestion_id)]
        tasks = prioritize_tasks(tasks)
        open_tasks = [task for task in tasks if not task.completed]
        today = local_date.isoformat()
        overdue = sorted((t for t in open_tasks if t.due_date and t.due_date < today), key=lambda t: t.due_date or "")
        due_today = [t for t in open_tasks if t.due_date == today]
        # A task with a planned time has a date in practice, so it never "needs a date".
        needs_date = [t for t in open_tasks
                      if t.due_date is None and t.needs_deadline_review and not (t.scheduled_start and t.scheduled_end)]

        events: list[CalendarEventSummary] = []
        status: CalendarStatus = "not_connected"
        warnings: list[str] = []
        if calendar is None:
            warnings.append("Calendar is not connected.")
        else:
            try:
                events = calendar.list_events_for_day(local_date, zone)
                status = "sample" if calendar.source == "sample" else "connected"
                if status == "sample":
                    warnings.append("These events are samples, not a real calendar.")
            except CalendarReconnectRequired:
                status = "reconnect_required"
                warnings.append("Calendar access expired. Reconnect it in Settings.")
            except CalendarUnavailable:
                status = "unavailable"
                warnings.append("Calendar could not be reached. Your tasks are shown without it.")

        now = now or datetime.now(zone)
        has_calendar = status in ("connected", "sample")
        scheduled = _scheduled_today(open_tasks, local_date, zone)
        blocks = [CalendarEventSummary(id=t.id, title=t.title, start_iso=t.scheduled_start or "",
                                       end_iso=t.scheduled_end or "") for t in scheduled]
        # Time the person set aside for a task is not free, with or without a calendar.
        slots = free_slots([*events, *blocks], local_date, zone, now) if has_calendar or blocks else []
        # Work that belongs to today: overdue, due today or given a time today. Free time ignores the blocks the
        # person set, because those blocks are this work.
        today_work = list({t.id: t for t in [*overdue, *due_today, *scheduled]}.values())
        free_total = sum(slot.minutes for slot in free_slots(events, local_date, zone, now))
        load = compute_workload(today_work, free_total, "calendar" if has_calendar else "assumed")
        conflicts = find_conflicts(scheduled, events)
        if conflicts:
            warnings.append(f"{_plural(len(conflicts), 'planned time')} overlap another event or task.")
        headline = f"{_plural(len(open_tasks), 'open task')} as of {today}."
        if status in ("connected", "sample"):
            headline += f" {_plural(len(events), 'event')}, {_plural(len(due_today), 'task')} due today"
            headline += f", {len(overdue)} overdue." if overdue else "."
        return BriefingResponse(
            local_date=local_date, headline=headline, events=events, tasks=tasks, calendar_status=status,
            free_slots=slots, overdue=overdue, due_today=due_today, needs_date=needs_date, warnings=warnings,
            scheduled=scheduled, workload=load, conflicts=conflicts,
            summary=summarize(events, slots, overdue, due_today, needs_date, has_calendar, zone, now, planned=scheduled),
        )
