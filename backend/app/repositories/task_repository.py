"""One process, with atomic confirmation, updates and deletion."""

from dataclasses import replace
from threading import Lock
from typing import Protocol

from app.models.task import TaskModel

ConfirmationKey = tuple[str, str, str | None, str]


def _key(task: TaskModel) -> ConfirmationKey | None:
    if task.suggestion_id is None:
        return None
    return task.user_id, task.source_type, task.source_message_id, task.suggestion_id


class TaskRepository(Protocol):
    def list_by_user(self, user_id: str) -> list[TaskModel]: ...
    def get_by_id(self, task_id: str, user_id: str) -> TaskModel | None: ...
    def save(self, task: TaskModel) -> TaskModel: ...
    def update(self, task_id: str, user_id: str, changes: dict) -> TaskModel | None: ...
    def delete(self, task_id: str, user_id: str) -> bool: ...
    def delete_all_for_user(self, user_id: str) -> int: ...


class InMemoryTaskRepository:
    def __init__(self) -> None:
        self._tasks: dict[str, TaskModel] = {}
        self._confirmations: dict[ConfirmationKey, str] = {}
        self._lock = Lock()

    def list_by_user(self, user_id: str) -> list[TaskModel]:
        with self._lock:
            return [t for t in self._tasks.values() if t.user_id == user_id]

    def _owned(self, task_id: str, user_id: str) -> TaskModel | None:
        task = self._tasks.get(task_id)
        return task if task and task.user_id == user_id else None

    def get_by_id(self, task_id: str, user_id: str) -> TaskModel | None:
        with self._lock:
            return self._owned(task_id, user_id)

    def save(self, task: TaskModel) -> TaskModel:
        key = _key(task)
        with self._lock:
            if key and key in self._confirmations:
                return self._tasks[self._confirmations[key]]
            if task.id in self._tasks:
                raise ValueError("Task id already exists")
            self._tasks[task.id] = task
            if key:
                self._confirmations[key] = task.id
            return task

    def update(self, task_id: str, user_id: str, changes: dict) -> TaskModel | None:
        if changes.keys() - {"title", "deadline_text", "due_date", "needs_deadline_review", "completed",
                             "scheduled_start", "scheduled_end", "calendar_event_id",
                             "category", "urgency", "subtasks"}:
            raise ValueError("Immutable task field")
        with self._lock:
            task = self._owned(task_id, user_id)
            if not task:
                return None
            updated = replace(task, **changes)
            self._tasks[task_id] = updated
            return updated

    def delete(self, task_id: str, user_id: str) -> bool:
        with self._lock:
            task = self._owned(task_id, user_id)
            if not task:
                return False
            if key := _key(task):
                del self._confirmations[key]
            del self._tasks[task_id]
            return True

    def delete_all_for_user(self, user_id: str) -> int:
        with self._lock:
            mine = [task for task in self._tasks.values() if task.user_id == user_id]
            for task in mine:
                if key := _key(task):
                    self._confirmations.pop(key, None)
                del self._tasks[task.id]
            return len(mine)
