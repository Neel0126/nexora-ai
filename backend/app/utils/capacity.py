"""Will the day's work fit, and do any planned blocks collide?

Pure arithmetic on minutes and times, so it can be checked by hand: 3 hours of work in 2 free hours is a
shortfall of 1 hour. Effort is the person's own steps when they made a checklist, else the length of the
time block they set, else a default.
"""

from datetime import datetime

from app.schemas.briefing import CalendarEventSummary, Conflict, Workload, WorkloadItem
from app.schemas.task import TaskRead

DEFAULT_EFFORT_MINUTES = 30


def effort_minutes(task: TaskRead) -> int:
    open_steps = [s.effort_minutes for s in task.subtasks if not s.done]
    if task.subtasks:
        return sum(open_steps)  # every step done means no work is left
    if task.scheduled_start and task.scheduled_end:
        try:
            length = datetime.fromisoformat(task.scheduled_end) - datetime.fromisoformat(task.scheduled_start)
            return max(5, int(length.total_seconds() // 60))
        except ValueError:
            pass
    return DEFAULT_EFFORT_MINUTES


def workload(tasks: list[TaskRead], free_minutes: int, basis: str = "calendar") -> Workload:
    items = [WorkloadItem(task_id=t.id, title=t.title, minutes=effort_minutes(t)) for t in tasks]
    work = sum(i.minutes for i in items)
    return Workload(work_minutes=work, free_minutes=free_minutes, shortfall_minutes=max(0, work - free_minutes),
                    spare_minutes=max(0, free_minutes - work), basis=basis, items=items)  # type: ignore[arg-type]


def _span(start_iso: str, end_iso: str) -> tuple[datetime, datetime] | None:
    try:
        start, end = datetime.fromisoformat(start_iso), datetime.fromisoformat(end_iso)
    except ValueError:
        return None
    return (start, end) if start.tzinfo and end.tzinfo and end > start else None


def find_conflicts(blocks: list[TaskRead], events: list[CalendarEventSummary]) -> list[Conflict]:
    """A task block that overlaps a timed event or another task block. Each pair is reported once."""
    spans = []
    for task in blocks:
        if task.scheduled_start and task.scheduled_end and (span := _span(task.scheduled_start, task.scheduled_end)):
            spans.append((task, span))
    found: list[Conflict] = []
    for index, (task, (start, end)) in enumerate(spans):
        others: list[tuple[str, str, str | None, tuple[datetime, datetime]]] = []
        for event in events:
            if not event.is_all_day and (span := _span(event.start_iso, event.end_iso)):
                others.append(("event", event.title, None, span))
        for other, span in spans[index + 1:]:
            others.append(("task", other.title, other.id, span))
        for kind, title, other_id, (o_start, o_end) in others:
            overlap = (min(end, o_end) - max(start, o_start)).total_seconds() / 60
            if overlap > 0:
                found.append(Conflict(task_id=task.id, task_title=task.title, other_kind=kind,  # type: ignore[arg-type]
                                      other_title=title, other_task_id=other_id, overlap_minutes=int(overlap),
                                      start_iso=max(start, o_start).isoformat(), end_iso=min(end, o_end).isoformat()))
    return found
