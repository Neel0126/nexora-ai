"""Domain model representing a confirmed productivity task."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4


@dataclass
class TaskModel:
    """Persisted or in-memory task confirmed by the user."""

    title: str
    source_sentence: str | None = None
    deadline_text: str | None = None
    needs_deadline_review: bool = False
    completed: bool = False
    user_id: str = "local-user"
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
