"""A short, safe record of what happened to a person's data, for the Activity history.

Each event is a kind and a few plain facts: a count, an id, a service name, the names of the fields that
changed, a task title the person chose. It never holds an email body, a source sentence, a token, a cookie or a
code. Anything outside the allowed keys is dropped when the event is recorded, so a careless caller cannot
leak it. Events live in memory (500 per person) and go with "Delete my data".
"""

from collections import deque
from datetime import UTC, datetime
from threading import Lock
from typing import Any
from uuid import uuid4

KINDS = {
    "inbox_listed", "message_read", "email_reviewed", "consent_changed", "ai_summary", "plan_generated",
    "task_added", "task_updated", "task_deleted", "suggestion_rejected", "rejection_undone",
    "steps_saved", "disconnected",
}
# key -> kind of value allowed
ALLOWED: dict[str, type] = {
    "task_id": str, "title": str, "message_id": str, "suggestion_id": str, "service": str, "method": str,
    "source_type": str, "scope": str, "count": int, "suggestions": int, "granted": bool, "consent_used": bool,
    "fields": list, "outcome": str,
}
FIELD_NAMES = {"title", "deadline_text", "due_date", "completed", "scheduled_start", "scheduled_end",
               "category", "urgency", "subtasks", "needs_deadline_review", "calendar_event_id"}
LIMIT = 500
TEXT_LIMIT = 80


def _clean(key: str, value: Any) -> Any | None:
    expected = ALLOWED.get(key)
    if expected is None or not isinstance(value, expected) or (expected is int and isinstance(value, bool)):
        return None
    if isinstance(value, str):
        return " ".join(value.split())[:TEXT_LIMIT] or None
    if isinstance(value, list):
        names = [v for v in value if isinstance(v, str) and v in FIELD_NAMES]
        return names[:10] or None
    return value


class AuditLog:
    def __init__(self, limit: int = LIMIT) -> None:
        self._events: dict[str, deque[dict[str, Any]]] = {}
        self._limit = limit
        self._lock = Lock()

    def record(self, user_id: str, kind: str, **detail: Any) -> None:
        if kind not in KINDS:
            raise ValueError("Unknown audit event")
        cleaned = {k: v for k, v in ((k, _clean(k, v)) for k, v in detail.items()) if v is not None}
        event = {"id": uuid4().hex[:16], "at": datetime.now(UTC).isoformat(), "kind": kind, "detail": cleaned}
        with self._lock:
            self._events.setdefault(user_id, deque(maxlen=self._limit)).append(event)

    def list(self, user_id: str, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            events = list(self._events.get(user_id, ()))
        return [dict(e, detail=dict(e["detail"])) for e in reversed(events)][:limit]

    def delete_user(self, user_id: str) -> int:
        with self._lock:
            return len(self._events.pop(user_id, ()))


class RejectionStore:
    """Suggestions the person said no to, so they stay out of the way and out of the day's plan."""

    def __init__(self) -> None:
        self._items: dict[str, dict[tuple[str, str | None, str], str]] = {}
        self._lock = Lock()

    def reject(self, user_id: str, source_type: str, message_id: str | None, suggestion_id: str, title: str) -> None:
        with self._lock:
            self._items.setdefault(user_id, {})[(source_type, message_id, suggestion_id)] = title[:TEXT_LIMIT]

    def undo(self, user_id: str, source_type: str, message_id: str | None, suggestion_id: str) -> bool:
        with self._lock:
            return self._items.get(user_id, {}).pop((source_type, message_id, suggestion_id), None) is not None

    def is_rejected(self, user_id: str, source_type: str, message_id: str | None, suggestion_id: str | None) -> bool:
        if suggestion_id is None:
            return False
        with self._lock:
            return (source_type, message_id, suggestion_id) in self._items.get(user_id, {})

    def ids_for_message(self, user_id: str, source_type: str, message_id: str) -> list[str]:
        with self._lock:
            return [s for (t, m, s) in self._items.get(user_id, {}) if t == source_type and m == message_id]

    def delete_user(self, user_id: str) -> int:
        with self._lock:
            return len(self._items.pop(user_id, {}))
