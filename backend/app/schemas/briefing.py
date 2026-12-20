"""Schemas for the daily briefing endpoint."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.task import TaskRead


class CalendarEventSummary(BaseModel):
    """Read-only summary of a calendar event."""

    id: str
    title: str
    start_iso: str
    end_iso: str
    is_all_day: bool = False


class FreeSlot(BaseModel):
    """A gap of at least 30 minutes inside working hours."""

    start_iso: str
    end_iso: str
    minutes: int


# not_connected: no calendar. sample: synthetic events for a test user. connected: the user's Google Calendar.
# reconnect_required / unavailable: Calendar failed, the tasks are still returned.
CalendarStatus = Literal["not_connected", "sample", "connected", "reconnect_required", "unavailable"]


AiFallback = Literal["consent_required", "not_available", "provider_failed"]


class WorkloadItem(BaseModel):
    task_id: str
    title: str
    minutes: int


class Workload(BaseModel):
    """Today's work against today's free time. shortfall_minutes is how much does not fit."""

    work_minutes: int = 0
    free_minutes: int = 0
    shortfall_minutes: int = 0
    spare_minutes: int = 0
    # calendar: free time comes from the connected calendar. assumed: no calendar, so the whole working day counts.
    basis: Literal["calendar", "assumed"] = "assumed"
    items: list[WorkloadItem] = Field(default_factory=list)


class Conflict(BaseModel):
    """A planned task block that overlaps an event or another planned block."""

    task_id: str
    task_title: str
    other_kind: Literal["event", "task"]
    other_title: str
    other_task_id: str | None = None
    overlap_minutes: int
    start_iso: str
    end_iso: str


class BriefingSummary(BaseModel):
    """A short, rule-written morning summary. No AI model is involved."""

    lines: list[str] = Field(default_factory=list)
    next_event: CalendarEventSummary | None = None
    best_slot: FreeSlot | None = None
    focus: list[TaskRead] = Field(default_factory=list)


class BriefingResponse(BaseModel):
    """Combined daily briefing containing schedule events and open tasks."""

    local_date: date
    headline: str
    events: list[CalendarEventSummary]
    tasks: list[TaskRead]
    calendar_status: CalendarStatus = "not_connected"
    free_slots: list[FreeSlot] = Field(default_factory=list)
    overdue: list[TaskRead] = Field(default_factory=list)
    due_today: list[TaskRead] = Field(default_factory=list)
    needs_date: list[TaskRead] = Field(default_factory=list)
    # Open tasks the person gave a time block today, earliest first. They also take time out of free_slots.
    scheduled: list[TaskRead] = Field(default_factory=list)
    summary: BriefingSummary = Field(default_factory=BriefingSummary)
    workload: Workload = Field(default_factory=Workload)
    conflicts: list[Conflict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class AiSummaryRequest(BaseModel):
    """Strict like every write: unknown fields are refused. Consent must be an explicit true."""

    model_config = ConfigDict(strict=True, extra="forbid")
    external_processing_consent: bool = False


class AiSummaryResponse(BaseModel):
    summary: str | None = None
    source: Literal["gemini", "local"] = "local"
    fallback_reason: AiFallback | None = None


class PlanSource(BaseModel):
    """Where a plan line came from, so the person can open it."""

    kind: Literal["task", "calendar"]
    label: str
    task_id: str | None = None
    message_id: str | None = None


class PlanEntry(BaseModel):
    kind: Literal["event", "task_block", "suggested"]
    title: str
    start_iso: str
    end_iso: str
    minutes: int
    reason: str = ""
    source: PlanSource


class PlanUnplaced(BaseModel):
    title: str
    minutes: int
    reason: str
    source: PlanSource


class PlanSourceStatus(BaseModel):
    name: Literal["calendar", "tasks"]
    status: Literal["ok", "sample", "unavailable", "not_connected", "reconnect_required"]
    message: str | None = None


class PlanResponse(BaseModel):
    """A day plan. The narrative is Gemini's only with consent, otherwise a fixed template."""

    local_date: date
    time_zone: str
    generated_at: str
    narrative: str
    narrative_source: Literal["gemini", "template"] = "template"
    fallback_reason: AiFallback | None = None
    entries: list[PlanEntry] = Field(default_factory=list)
    unplaced: list[PlanUnplaced] = Field(default_factory=list)
    workload: Workload = Field(default_factory=Workload)
    conflicts: list[Conflict] = Field(default_factory=list)
    sources: list[PlanSourceStatus] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
