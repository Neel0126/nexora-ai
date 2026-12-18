"""Schemas for the daily briefing endpoint."""

from datetime import date
from pydantic import BaseModel, Field

from app.schemas.task import TaskRead


class CalendarEventSummary(BaseModel):
    """Read-only summary of a calendar event."""

    id: str
    title: str
    start_iso: str
    end_iso: str
    is_all_day: bool = False


class BriefingResponse(BaseModel):
    """Combined daily briefing containing schedule events and open tasks."""

    local_date: date
    headline: str
    events: list[CalendarEventSummary]
    tasks: list[TaskRead]
    warnings: list[str] = Field(default_factory=list)
