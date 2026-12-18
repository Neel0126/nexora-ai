"""Confirmed task management service."""

from app.models.task import TaskModel
from app.repositories.task_repository import InMemoryTaskRepository
from app.schemas.task import TaskCreate, TaskRead, TaskUpdate


def _to_schema(model: TaskModel) -> TaskRead:
    return TaskRead(
        id=model.id,
        title=model.title,
        source_sentence=model.source_sentence,
        deadline_text=model.deadline_text,
        needs_deadline_review=model.needs_deadline_review,
        completed=model.completed,
        created_at=model.created_at,
    )


class TaskService:
    """Create, list, update, and delete user-scoped tasks."""

    def __init__(self, repository: InMemoryTaskRepository) -> None:
        self._repository = repository

    def list_tasks(self, user_id: str = "local-user") -> list[TaskRead]:
        return [_to_schema(t) for t in self._repository.list_by_user(user_id)]

    def create_task(self, payload: TaskCreate, user_id: str = "local-user") -> TaskRead:
        model = TaskModel(
            title=payload.title,
            source_sentence=payload.source_sentence,
            deadline_text=payload.deadline_text,
            needs_deadline_review=payload.needs_deadline_review or payload.deadline_text is None,
            user_id=user_id,
        )
        saved = self._repository.save(model)
        return _to_schema(saved)

    def update_task(
        self, task_id: str, payload: TaskUpdate, user_id: str = "local-user"
    ) -> TaskRead | None:
        task = self._repository.get_by_id(task_id, user_id)
        if task is None:
            return None
        if payload.title is not None:
            task.title = payload.title
        if payload.deadline_text is not None:
            task.deadline_text = payload.deadline_text
        if payload.needs_deadline_review is not None:
            task.needs_deadline_review = payload.needs_deadline_review
        if payload.completed is not None:
            task.completed = payload.completed
        return _to_schema(task)

    def delete_task(self, task_id: str, user_id: str = "local-user") -> bool:
        return self._repository.delete(task_id, user_id)
