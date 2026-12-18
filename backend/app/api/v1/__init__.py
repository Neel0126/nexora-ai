"""Version 1 API routers."""

from fastapi import APIRouter

from app.api.v1 import auth, briefing, calendar, emails, tasks

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(emails.router, prefix="/emails", tags=["emails"])
api_router.include_router(calendar.router, prefix="/calendar", tags=["calendar"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
api_router.include_router(briefing.router, prefix="/briefing", tags=["briefing"])
