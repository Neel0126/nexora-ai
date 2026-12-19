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
    warnings: list[str] = Field(default_factory=list)


AiFallback = Literal["consent_required", "not_available", "provider_failed"]


class AiSummaryRequest(BaseModel):
    """Strict like every write: unknown fields are refused. Consent must be an explicit true."""

    model_config = ConfigDict(strict=True, extra="forbid")
    external_processing_consent: bool = False


class AiSummaryResponse(BaseModel):
    summary: str | None = None
    source: Literal["gemini", "local"] = "local"
    fallback_reason: AiFallback | None = None
