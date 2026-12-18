"""HTTP composition root. Only development loopback requests receive a local identity."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.ai.providers.base import AIProvider
from app.ai.providers.local import LocalProvider
from app.core.config import Settings
from app.repositories.task_repository import TaskRepository
from app.services.briefing_service import BriefingService
from app.services.email_service import EmailReviewService
from app.services.task_service import TaskService


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_current_user(request: Request, settings: Settings = Depends(get_app_settings)) -> str:
    if settings.environment != "development" or not request.client:
        raise HTTPException(401, "Authentication required")
    if request.client.host not in {"127.0.0.1", "::1", "testclient"}:
        raise HTTPException(401, "Authentication required")
    return "local-user"


CurrentUser = Annotated[str, Depends(get_current_user)]


def get_task_repository(request: Request) -> TaskRepository:
    return request.app.state.tasks


def get_review_provider() -> AIProvider:
    return LocalProvider()


def get_email_review_service(provider: AIProvider = Depends(get_review_provider)) -> EmailReviewService:
    return EmailReviewService(provider)


def get_task_service(repository: TaskRepository = Depends(get_task_repository)) -> TaskService:
    return TaskService(repository)


def get_briefing_service(task_service: TaskService = Depends(get_task_service)) -> BriefingService:
    return BriefingService(task_service)
