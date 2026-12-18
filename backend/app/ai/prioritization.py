"""Prioritization helpers for combining tasks and schedule events."""

from app.schemas.task import TaskRead


def prioritize_tasks(tasks: list[TaskRead]) -> list[TaskRead]:
    """Order incomplete tasks first, surfacing items with deadlines or review flags."""
    return sorted(
        tasks,
        key=lambda task: (
            task.completed,
            task.deadline_text is None,
            not task.needs_deadline_review,
            task.created_at,
        ),
    )
