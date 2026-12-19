"""Pydantic request and response schemas."""

from app.schemas.briefing import BriefingResponse, BriefingSummary, CalendarEventSummary, FreeSlot
from app.schemas.email import EXAMPLE, Email, Review, Suggestion
from app.schemas.task import TaskCreate, TaskRead, TaskUpdate

__all__ = [
    "EXAMPLE",
    "Email",
    "Suggestion",
    "Review",
    "TaskCreate",
    "TaskRead",
    "TaskUpdate",
    "CalendarEventSummary",
    "FreeSlot",
    "BriefingSummary",
    "BriefingResponse",
]
