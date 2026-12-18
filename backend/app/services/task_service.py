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
        if payload.deadline_text is None:
            data["needs_deadline_review"] = True
        saved = self._repository.save(TaskModel(user_id=user_id, **data))
        return TaskRead.model_validate(saved)

    def update_task(self, task_id: str, payload: TaskUpdate, user_id: str) -> TaskRead | None:
        changes = payload.model_dump(exclude_unset=True)
        if "deadline_text" in changes:
            changes.setdefault("needs_deadline_review", payload.deadline_text is None)
        updated = self._repository.update(task_id, user_id, changes)
        return TaskRead.model_validate(updated) if updated else None

    def delete_task(self, task_id: str, user_id: str) -> bool:
        return self._repository.delete(task_id, user_id)
