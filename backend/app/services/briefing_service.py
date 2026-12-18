"""Daily briefing service combining schedule and prioritized tasks."""

from datetime import date

from app.ai.prioritization import prioritize_tasks
from app.integrations.google_calendar import GoogleCalendarClient
from app.schemas.briefing import BriefingResponse
from app.services.task_service import TaskService


class BriefingService:
    """Assemble an on-demand daily briefing for a local date."""

    def __init__(
        self,
        task_service: TaskService,
        calendar_client: GoogleCalendarClient | None = None,
    ) -> None:
        self._task_service = task_service
        self._calendar_client = calendar_client or GoogleCalendarClient()

    def build_briefing(
        self, local_date: date, user_id: str = "local-user"
    ) -> BriefingResponse:
        tasks = prioritize_tasks(self._task_service.list_tasks(user_id=user_id))
        events = self._calendar_client.list_events_for_day(local_date)
        open_count = sum(1 for task in tasks if not task.completed)
        headline = (
            f"{open_count} open task(s) and {len(events)} event(s) for {local_date.isoformat()}."
        )
        return BriefingResponse(
            local_date=local_date,
            headline=headline,
            events=events,
            tasks=tasks,
            warnings=[],
        )
