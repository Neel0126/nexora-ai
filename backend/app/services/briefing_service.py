"""Prioritized tasks for a requested date. Calendar data is unavailable in Week 1."""

from datetime import date

from app.ai.prioritization import prioritize_tasks
from app.schemas.briefing import BriefingResponse
from app.services.task_service import TaskService


class BriefingService:
    def __init__(self, task_service: TaskService) -> None:
        self._task_service = task_service

    def build_briefing(self, local_date: date, user_id: str) -> BriefingResponse:
        tasks = prioritize_tasks(self._task_service.list_tasks(user_id))
        count = sum(not task.completed for task in tasks)
        noun = "task" if count == 1 else "tasks"
        return BriefingResponse(
            local_date=local_date,
            headline=f"{count} open {noun} as of {local_date.isoformat()}.",
            events=[],
            tasks=tasks,
            warnings=["Calendar is not connected."],
        )
