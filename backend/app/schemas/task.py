"""Client-writable fields are distinct from server-owned task data."""

from typing import Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, model_validator

from app.schemas.email import Deadline, DueDate, Sentence, SourceId, StrictInput, Title


class TaskCreate(StrictInput):
    title: Title
    source_sentence: Sentence | None = None
    deadline_text: Deadline | None = None
    due_date: DueDate | None = None
    needs_deadline_review: bool = False
    source_type: Literal["manual", "paste", "email"] = "manual"
    source_message_id: SourceId | None = None
    suggestion_id: SourceId | None = None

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

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Supply at least one change")
        if any(getattr(self, key) is None for key in self.model_fields_set - {"deadline_text", "due_date"}):
            raise ValueError("Only the deadline and due date may be cleared")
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
    source_type: Literal["manual", "paste", "email"]
    source_message_id: SourceId | None
    suggestion_id: SourceId | None
