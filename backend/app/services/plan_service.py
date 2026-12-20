"""Plan my day: today's events and open tasks laid out in time, with what does not fit said plainly.

The order is fixed rules, not a model: events and the blocks the person already set stay where they are,
then overdue work, then work due today, each placed whole into the first free gap that holds it. The
narrative above the plan is a fixed template. Gemini writes it only with the person's consent and falls back to
the template on any failure, so the plan itself never depends on a model. Completed and rejected tasks are
left out before anything is worked out, because the briefing they come from already excludes them.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.ai.providers.gemini import GeminiError, GeminiProvider
from app.schemas.briefing import (
    BriefingResponse, PlanEntry, PlanResponse, PlanSource, PlanSourceStatus, PlanUnplaced,
)
from app.schemas.task import TaskRead
from app.services.briefing_ai import gemini_summary
from app.utils.capacity import effort_minutes


def _hours(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    if hours and rest:
        return f"{hours} h {rest} min"
    return f"{hours} h" if hours else f"{rest} min"


def _source(task: TaskRead) -> PlanSource:
    label = "Task from an email" if task.source_type == "email" else ("Task from pasted text" if task.source_type == "paste" else "Task you added")
    return PlanSource(kind="task", label=label, task_id=task.id,
                      message_id=task.source_message_id if task.source_type == "email" else None)


def _sources(briefing: BriefingResponse) -> list[PlanSourceStatus]:
    calendar_messages = {
        "ok": None, "connected": None, "sample": "These events are samples, not a real calendar.",
        "not_connected": "Calendar is not connected, so meetings are not part of this plan.",
        "reconnect_required": "Calendar access expired. Reconnect it in Settings. The plan leaves meetings out.",
        "unavailable": "Calendar could not be reached. The plan leaves meetings out.",
    }
    status = briefing.calendar_status
    return [
        PlanSourceStatus(name="calendar", status="ok" if status == "connected" else status,
                         message=calendar_messages[status]),
        PlanSourceStatus(name="tasks", status="ok"),
    ]


def template_narrative(briefing: BriefingResponse, unplaced: list[PlanUnplaced], zone: ZoneInfo) -> str:
    load = briefing.workload
    parts = [f"{len(briefing.events)} event{'' if len(briefing.events) == 1 else 's'} and "
             f"{len(load.items)} task{'' if len(load.items) == 1 else 's'} to do today."]
    if load.items:
        parts.append(f"The work is about {_hours(load.work_minutes)} and you have about {_hours(load.free_minutes)} free.")
        if load.shortfall_minutes:
            parts.append(f"That is {_hours(load.shortfall_minutes)} short, so something has to move.")
        else:
            parts.append(f"That leaves about {_hours(load.spare_minutes)} spare.")
    else:
        parts.append("Nothing is due, overdue or planned for today.")
    if briefing.conflicts:
        parts.append(f"{len(briefing.conflicts)} planned time{' overlaps' if len(briefing.conflicts) == 1 else 's overlap'} something else.")
    first = briefing.overdue[0] if briefing.overdue else (briefing.due_today[0] if briefing.due_today else None)
    if first:
        parts.append(f"Start with “{first.title}”.")
    if unplaced:
        parts.append(f"{len(unplaced)} did not fit in a free gap today.")
    return " ".join(parts)


def build_plan(
    briefing: BriefingResponse, zone: ZoneInfo, now: datetime, consent: bool = False,
    ai: GeminiProvider | None = None,
) -> PlanResponse:
    entries: list[PlanEntry] = []
    for event in briefing.events:
        if event.is_all_day:
            continue
        try:
            start, end = datetime.fromisoformat(event.start_iso), datetime.fromisoformat(event.end_iso)
        except ValueError:
            continue
        entries.append(PlanEntry(kind="event", title=event.title, start_iso=event.start_iso, end_iso=event.end_iso,
                                 minutes=int((end - start).total_seconds() // 60),
                                 source=PlanSource(kind="calendar", label="Google Calendar" if briefing.calendar_status == "connected" else "Sample calendar")))
    placed_ids = set()
    for task in briefing.scheduled:
        assert task.scheduled_start and task.scheduled_end
        entries.append(PlanEntry(kind="task_block", title=task.title, start_iso=task.scheduled_start,
                                 end_iso=task.scheduled_end, minutes=effort_minutes(task),
                                 reason="You planned this time.", source=_source(task)))
        placed_ids.add(task.id)

    # Free gaps already exclude events and the blocks the person set. Fill them in priority order.
    gaps = [[datetime.fromisoformat(s.start_iso), datetime.fromisoformat(s.end_iso)] for s in briefing.free_slots]
    unplaced: list[PlanUnplaced] = []
    waiting = [t for t in [*briefing.overdue, *briefing.due_today] if t.id not in placed_ids]
    for task in dict((t.id, t) for t in waiting).values():
        need = effort_minutes(task)
        for gap in gaps:
            if (gap[1] - gap[0]) >= timedelta(minutes=need):
                start = gap[0]
                gap[0] = start + timedelta(minutes=need)
                entries.append(PlanEntry(
                    kind="suggested", title=task.title, start_iso=start.isoformat(),
                    end_iso=(start + timedelta(minutes=need)).isoformat(), minutes=need,
                    reason="Overdue" if task in briefing.overdue else "Due today", source=_source(task)))
                break
        else:
            longest = max(((g[1] - g[0]).total_seconds() // 60 for g in gaps), default=0)
            unplaced.append(PlanUnplaced(
                title=task.title, minutes=need, source=_source(task),
                reason=f"Needs {_hours(need)}, and the longest free gap left is {_hours(int(longest))}." if longest
                else f"Needs {_hours(need)}, and no free time is left today."))
    entries.sort(key=lambda e: datetime.fromisoformat(e.start_iso))

    warnings = [w for w in briefing.warnings if w != "These events are samples, not a real calendar."]
    sources = _sources(briefing)
    for src in sources:
        if src.message and src.status in {"unavailable", "reconnect_required", "not_connected"} and src.message not in warnings:
            warnings.insert(0, src.message)
    if briefing.workload.basis == "assumed" and briefing.workload.items:
        warnings.append("Free time assumes no meetings, because no calendar is connected.")

    narrative, source, reason = template_narrative(briefing, unplaced, zone), "template", None
    if not consent:
        reason = "consent_required"
    elif ai is None:
        reason = "not_available"
    else:
        try:
            narrative, source = gemini_summary(ai, briefing, zone), "gemini"
        except GeminiError:
            reason = "provider_failed"
    return PlanResponse(
        local_date=briefing.local_date, time_zone=str(zone), generated_at=now.isoformat(), narrative=narrative,
        narrative_source=source, fallback_reason=reason, entries=entries, unplaced=unplaced,
        workload=briefing.workload, conflicts=briefing.conflicts, sources=sources, warnings=warnings,
    )
