"""Version 1 API routers.

``public_router`` holds sign-in endpoints. Everything in ``api_router`` requires a
signed-in user; main.py attaches that dependency.
"""

from fastapi import APIRouter

from app.api.v1 import account, activity, auth, briefing, calendar, emails, inbox, suggestions, tasks

public_router = APIRouter()
public_router.include_router(auth.router, prefix="/auth", tags=["auth"])

api_router = APIRouter()
api_router.include_router(emails.router, prefix="/emails", tags=["emails"])
api_router.include_router(inbox.router, prefix="/inbox", tags=["inbox"])
api_router.include_router(calendar.router, prefix="/calendar", tags=["calendar"])
api_router.include_router(account.router, prefix="/account", tags=["account"])
api_router.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
api_router.include_router(briefing.router, prefix="/briefing", tags=["briefing"])
api_router.include_router(suggestions.router, prefix="/suggestions", tags=["suggestions"])
api_router.include_router(activity.router, prefix="/activity", tags=["activity"])
