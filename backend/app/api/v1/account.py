"""Account summary and data deletion.

GET    /account/summary  what Nexora holds for the signed-in user and which options exist
DELETE /account/data     removes saved tasks, disconnects and revokes Gmail and Calendar, ends every session
"""

from fastapi import APIRouter, Depends, Request, Response

from app.core.config import Settings
from app.core.dependencies import (
    CurrentIdentity, get_app_settings, get_current_identity, get_session_store, get_task_service,
)
from app.core.sessions import SESSION_COOKIE, SessionStore
from app.integrations.google_calendar import CalendarReconnectRequired, CalendarUnavailable
from app.integrations.google_calendar_write import GoogleCalendarWriter
from app.services.task_service import TaskService

router = APIRouter()


@router.get("/summary")
def summary(
    request: Request,
    identity: CurrentIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_app_settings),
    tasks: TaskService = Depends(get_task_service),
) -> dict[str, object]:
    store = request.app.state.tokens
    return {
        "email": identity.email,
        "task_count": len(tasks.list_tasks(identity.user_id)),
        "gmail_connected": identity.auth_mode == "google" and store.available and store.has(identity.user_id),
        "calendar_connected": identity.auth_mode == "google" and store.available
        and store.has(identity.user_id, "calendar"),
        "calendar_write_connected": identity.auth_mode == "google" and store.available
        and store.has(identity.user_id, "calendar_write"),
        # True only when the server is set up to call Gemini. Nothing is sent without the user's consent.
        "external_ai_available": settings.review_provider == "gemini" and bool(settings.gemini_api_key),
        "storage": request.app.state.storage["driver"],
    }


@router.delete("/data")
def delete_my_data(
    request: Request,
    response: Response,
    identity: CurrentIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_app_settings),
    tasks: TaskService = Depends(get_task_service),
    sessions: SessionStore = Depends(get_session_store),
) -> dict[str, object]:
    """Local data goes first, so access ends even if Google cannot be reached to revoke Gmail."""
    deleted = tasks.delete_all(identity.user_id)
    store = request.app.state.tokens
    stored = store.get(identity.user_id)
    calendar = store.get(identity.user_id, "calendar")
    writes = store.get(identity.user_id, "calendar_write")
    google = request.app.state.google_oauth
    calendar_removed = False
    if writes is not None:
        try:  # the whole Nexora tasks calendar goes with the data, while the permission still works
            GoogleCalendarWriter(settings, google, store, identity.user_id,
                                 request.app.state.calendar_transport).delete_calendar()
            calendar_removed = True
        except (CalendarReconnectRequired, CalendarUnavailable):
            pass
    store.delete(identity.user_id)
    store.delete(identity.user_id, "calendar")
    store.delete(identity.user_id, "calendar_write")
    write_revoked = bool(writes) and google.revoke(writes.refresh_token)
    revoked = bool(stored) and google.revoke(stored.refresh_token)
    if stored and calendar and calendar.refresh_token == stored.refresh_token:
        calendar_revoked = revoked  # one Google permission covers both, so it is revoked once
    else:
        calendar_revoked = bool(calendar) and google.revoke(calendar.refresh_token)
    sessions.delete_user(identity.user_id)
    # The activity history and remembered rejections are part of what "delete my data" removes.
    request.app.state.audit.delete_user(identity.user_id)
    request.app.state.rejections.delete_user(identity.user_id)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, secure=settings.secure_cookies,
                           samesite="lax")
    return {"tasks_deleted": deleted, "gmail_disconnected": stored is not None,
            "gmail_revoked": revoked, "calendar_disconnected": calendar is not None,
            "calendar_revoked": calendar_revoked, "calendar_write_disconnected": writes is not None,
            "calendar_write_revoked": write_revoked, "task_calendar_removed": calendar_removed,
            "signed_out": True}
