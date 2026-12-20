"""Immutable records shared with the repository."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import uuid4


@dataclass(frozen=True, slots=True)
class TaskModel:
    user_id: str
    title: str
    source_type: str = "manual"
    source_message_id: str | None = None
    suggestion_id: str | None = None
    source_sentence: str | None = None
    deadline_text: str | None = None
    due_date: str | None = None
    # A time block the person chose. ISO 8601 with an offset. calendar_event_id is the Google event, if one was added.
    scheduled_start: str | None = None
    scheduled_end: str | None = None
    calendar_event_id: str | None = None
    # Labels the person can change. "uncertain" means the rules could not tell.
    category: str = "uncertain"
    urgency: str = "uncertain"
    # Ordered steps the person chose: dicts with id, title, effort_minutes, depends_on and done.
    subtasks: tuple[dict, ...] = ()
    needs_deadline_review: bool = False
    completed: bool = False
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
