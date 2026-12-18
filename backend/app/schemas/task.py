"""Schemas for confirmed tasks."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class TaskCreate(BaseModel):
    """Payload to create a confirmed task from an email suggestion or manual entry."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=300)
    source_sentence: str | None = Field(default=None, max_length=20000)
    deadline_text: str | None = Field(default=None, max_length=120)
    needs_deadline_review: bool = False


class TaskUpdate(BaseModel):
    """Partial update payload for a task."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=300)
    deadline_text: str | None = Field(default=None, max_length=120)
    needs_deadline_review: bool | None = None
    completed: bool | None = None


class TaskRead(BaseModel):
    """Serialized task returned by the API."""

    id: str
    title: str
    source_sentence: str | None = None
    deadline_text: str | None = None
    needs_deadline_review: bool = False
    completed: bool = False
    created_at: datetime
