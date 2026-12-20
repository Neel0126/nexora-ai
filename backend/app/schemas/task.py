"""Client-writable fields are distinct from server-owned task data."""

from typing import Literal, Self

from datetime import timedelta

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.schemas.email import Deadline, DueDate, Sentence, SourceId, StrictInput, Title
from app.schemas.insights import MAX_SUBTASKS, Category, Subtask, Urgency, check_subtasks


class TaskCreate(StrictInput):
    title: Title
    source_sentence: Sentence | None = None
    deadline_text: Deadline | None = None
    due_date: DueDate | None = None
    needs_deadline_review: bool = False
    source_type: Literal["manual", "paste", "email"] = "manual"
    source_message_id: SourceId | None = None
    suggestion_id: SourceId | None = None
    # Left out, the server labels the task itself. A person's own choice is kept as sent.
    category: Category | None = None
    urgency: Urgency | None = None

    @model_validator(mode="after")
    def validate_source(self) -> Self:
        if self.source_type != "manual" and not self.source_sentence:
            raise ValueError("An email task requires its source sentence")
        return self


class TaskUpdate(StrictInput):
    title: Title | None = None
    deadline_text: Deadline | None = None
    due_date: DueDate | None = None
    needs_deadline_review: bool | None = None
    completed: bool | None = None
    category: Category | None = None
    urgency: Urgency | None = None
    subtasks: list[Subtask] | None = Field(default=None, max_length=MAX_SUBTASKS, strict=False)
    # A time block for the task. Set both together, or clear both together.
    # Strict mode would refuse an ISO string, so these two parse text. A time without an offset is still refused.
    scheduled_start: AwareDatetime | None = Field(default=None, strict=False)
    scheduled_end: AwareDatetime | None = Field(default=None, strict=False)

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one change")
        clearable = {"deadline_text", "due_date", "scheduled_start", "scheduled_end"}
        if self.subtasks is not None:
            check_subtasks(self.subtasks)
        if any(getattr(self, key) is None for key in self.model_fields_set - clearable):
            raise ValueError("Only the deadline, due date and schedule may be cleared")
        if ("scheduled_start" in self.model_fields_set) != ("scheduled_end" in self.model_fields_set):
            raise ValueError("Set the schedule start and end together")
        if (self.scheduled_start is None) != (self.scheduled_end is None):
            raise ValueError("Set or clear the schedule start and end together")
        if self.scheduled_start and self.scheduled_end:
            length = self.scheduled_end - self.scheduled_start
            if length < timedelta(minutes=5) or length > timedelta(hours=12):
                raise ValueError("A scheduled block is between 5 minutes and 12 hours")
        return self


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: Title
    source_sentence: Sentence | None
    deadline_text: Deadline | None
    due_date: DueDate | None = None
    needs_deadline_review: bool
    completed: bool
    created_at: AwareDatetime
    scheduled_start: str | None = None
    scheduled_end: str | None = None
    calendar_event_id: str | None = None
    category: Category = "uncertain"
    urgency: Urgency = "uncertain"
    subtasks: list[Subtask] = Field(default_factory=list)
    source_type: Literal["manual", "paste", "email"]
    source_message_id: SourceId | None
    suggestion_id: SourceId | None
