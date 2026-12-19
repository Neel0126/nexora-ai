"""Business rules for explicit task confirmation and updates."""

from hashlib import sha256

from app.models.task import TaskModel
from app.repositories.task_repository import TaskRepository
from app.schemas.task import TaskCreate, TaskRead, TaskUpdate


class TaskService:
    def __init__(self, repository: TaskRepository) -> None:
        self._repository = repository

    def list_tasks(self, user_id: str) -> list[TaskRead]:
        return [TaskRead.model_validate(t) for t in self._repository.list_by_user(user_id)]

    def create_task(self, payload: TaskCreate, user_id: str) -> TaskRead:
        data = payload.model_dump()
        if not payload.suggestion_id and (payload.source_sentence or payload.source_message_id):
            # Older clients sent just a sentence and a title. Never merge on sentence alone.
            identity = repr((payload.source_sentence, payload.title, payload.deadline_text))
            data["suggestion_id"] = sha256(identity.encode()).hexdigest()
        # A task needs review while it has neither a deadline phrase nor a confirmed date.
        data["needs_deadline_review"] = payload.deadline_text is None and payload.due_date is None
        saved = self._repository.save(TaskModel(user_id=user_id, **data))
        return TaskRead.model_validate(saved)

    def update_task(self, task_id: str, payload: TaskUpdate, user_id: str) -> TaskRead | None:
        changes = payload.model_dump(exclude_unset=True)
        if "deadline_text" in changes or "due_date" in changes:
            current = self._repository.get_by_id(task_id, user_id)
            if current is None:
                return None
            phrase = changes.get("deadline_text", current.deadline_text)
            due = changes.get("due_date", current.due_date)
            changes["needs_deadline_review"] = phrase is None and due is None
        updated = self._repository.update(task_id, user_id, changes)
        return TaskRead.model_validate(updated) if updated else None

    def delete_task(self, task_id: str, user_id: str) -> bool:
        return self._repository.delete(task_id, user_id)

    def delete_all(self, user_id: str) -> int:
        return self._repository.delete_all_for_user(user_id)
