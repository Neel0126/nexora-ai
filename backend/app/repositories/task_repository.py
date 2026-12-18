"""Task persistence repository (in-memory starter implementation)."""

from app.models.task import TaskModel


class InMemoryTaskRepository:
    """Thread-safe-enough local starter repository scoped by user_id."""

    def __init__(self) -> None:
        self._tasks: dict[str, TaskModel] = {}

    def list_by_user(self, user_id: str) -> list[TaskModel]:
        return [task for task in self._tasks.values() if task.user_id == user_id]

    def get_by_id(self, task_id: str, user_id: str) -> TaskModel | None:
        task = self._tasks.get(task_id)
        if task is None or task.user_id != user_id:
            return None
        return task

    def save(self, task: TaskModel) -> TaskModel:
        # Prevent duplicate confirmed tasks for the same user & source sentence.
        if task.source_sentence:
            for existing in self._tasks.values():
                if (
                    existing.user_id == task.user_id
                    and existing.source_sentence == task.source_sentence
                ):
                    return existing
        self._tasks[task.id] = task
        return task

    def delete(self, task_id: str, user_id: str) -> bool:
        task = self.get_by_id(task_id, user_id)
        if task is None:
            return False
        del self._tasks[task_id]
        return True
