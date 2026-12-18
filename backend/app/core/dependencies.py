"""FastAPI dependency providers."""

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.repositories.task_repository import InMemoryTaskRepository
from app.services.briefing_service import BriefingService
from app.services.email_service import EmailReviewService
from app.services.task_service import TaskService

_task_repository = InMemoryTaskRepository()


def get_app_settings() -> Settings:
    """Provide application settings."""
    return get_settings()


def get_task_repository() -> InMemoryTaskRepository:
    """Provide the configured task repository."""
    return _task_repository


def get_email_review_service() -> EmailReviewService:
    """Provide the email review service."""
    return EmailReviewService()


def get_task_service(
    repository: InMemoryTaskRepository = Depends(get_task_repository),
) -> TaskService:
    """Provide the task management service."""
    return TaskService(repository=repository)


def get_briefing_service(
    task_service: TaskService = Depends(get_task_service),
) -> BriefingService:
    """Provide the daily briefing service."""
    return BriefingService(task_service=task_service)
