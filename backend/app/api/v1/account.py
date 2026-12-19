"""Account summary and data deletion.

GET    /account/summary  what Nexora holds for the signed-in user and which options exist
DELETE /account/data     removes saved tasks, disconnects and revokes Gmail, ends every session
"""

from fastapi import APIRouter, Depends, Request, Response

from app.core.config import Settings
from app.core.dependencies import (
    CurrentIdentity, get_app_settings, get_current_identity, get_session_store, get_task_service,
)
from app.core.sessions import SESSION_COOKIE, SessionStore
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
    store.delete(identity.user_id)
    revoked = bool(stored) and request.app.state.google_oauth.revoke(stored.refresh_token)
    sessions.delete_user(identity.user_id)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, secure=settings.secure_cookies,
                           samesite="lax")
    return {"tasks_deleted": deleted, "gmail_disconnected": stored is not None,
            "gmail_revoked": revoked, "signed_out": True}
