"""Sign-in, sign-out and the protected session endpoint.

GET  /auth/status            public: auth mode and whether Google OAuth is configured
GET  /auth/session           protected: the signed-in user, or 401
GET  /auth/google/login      redirects to Google (AUTH_MODE=google)
GET  /auth/google/callback   Google redirects here; creates the session
POST /auth/dev/login         development only (AUTH_MODE=dev): sign in as a test user
POST /auth/logout            deletes the session; always succeeds
"""

from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import Field

from app.core.config import Settings
from app.core.dependencies import (
    CurrentIdentity, get_app_settings, get_current_identity, get_session_store, is_loopback,
)
from app.core.sessions import OAUTH_STATE_COOKIE, PENDING_LOGIN_MINUTES, SESSION_COOKIE, SessionStore
from app.integrations.google_auth import (
    GoogleAuthError, build_authorization_url, get_oauth_configuration_status, identity_from_id_token,
)
from app.schemas.email import StrictInput

router = APIRouter()
AUTH_PATH = "/api/v1/auth"


class DevLogin(StrictInput):
    email: str = Field(min_length=3, max_length=254)


def _user(identity: CurrentIdentity) -> dict[str, str]:
    return {"id": identity.user_id, "email": identity.email, "name": identity.name}


def _set_session_cookie(response: Response, session_id: str, settings: Settings) -> None:
    response.set_cookie(
        SESSION_COOKIE, session_id, max_age=int(settings.session_ttl_hours * 3600),
        httponly=True, secure=settings.secure_cookies, samesite="lax", path="/",
    )


def _frontend(settings: Settings, error: str | None = None) -> RedirectResponse:
    url = settings.frontend_url.rstrip("/") + "/"
    if error:
        url += "?" + urlencode({"auth_error": error})
    response = RedirectResponse(url, status_code=303)
    response.delete_cookie(OAUTH_STATE_COOKIE, path=AUTH_PATH)
    return response


@router.get("/status")
def auth_status(settings: Settings = Depends(get_app_settings)) -> dict[str, object]:
    """Public. Tells the UI which sign-in to offer. Never includes secrets."""
    return {
        "mode": settings.auth_mode,
        "connected": False,  # Gmail/Calendar access is not connected until Week 3.
        "google_oauth": get_oauth_configuration_status(settings),
        "dev_test_users": sorted(settings.allowed_test_users) if settings.auth_mode == "dev" else [],
    }


@router.get("/session")
def current_session(identity: CurrentIdentity = Depends(get_current_identity)) -> dict[str, object]:
    return {"authenticated": True, "mode": identity.auth_mode, "user": _user(identity)}


@router.get("/google/login")
def google_login(
    settings: Settings = Depends(get_app_settings), sessions: SessionStore = Depends(get_session_store),
):
    if settings.auth_mode != "google":
        raise HTTPException(404, "Not found")
    if not (settings.google_client_id and settings.google_client_secret):
        return _frontend(settings, "not_configured")
    pending = sessions.start_login()
    response = RedirectResponse(
        build_authorization_url(settings, pending.state, pending.code_verifier, pending.nonce),
        status_code=303,
    )
    # Binds the callback to this browser and prevents login CSRF.
    response.set_cookie(
        OAUTH_STATE_COOKIE, pending.state, max_age=PENDING_LOGIN_MINUTES * 60,
        httponly=True, secure=settings.secure_cookies, samesite="lax", path=AUTH_PATH,
    )
    return response


@router.get("/google/callback")
def google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    settings: Settings = Depends(get_app_settings),
    sessions: SessionStore = Depends(get_session_store),
):
    if settings.auth_mode != "google":
        raise HTTPException(404, "Not found")
    if error:
        return _frontend(settings, "access_denied")
    cookie_state = request.cookies.get(OAUTH_STATE_COOKIE)
    pending = sessions.finish_login(state) if state and state == cookie_state else None
    if pending is None or not code:
        return _frontend(settings, "invalid_state")
    try:
        tokens = request.app.state.google_oauth.exchange_code(settings, code, pending.code_verifier)
        identity = identity_from_id_token(str(tokens.get("id_token", "")), settings, pending.nonce)
    except GoogleAuthError as exc:
        return _frontend(settings, str(exc))
    if identity.email not in settings.allowed_test_users:
        return _frontend(settings, "not_allowed")
    # Tokens are discarded here. Gmail access arrives in Week 3 with encrypted storage.
    session = sessions.create("google:" + identity.subject, identity.email, identity.name, "google")
    response = _frontend(settings)
    _set_session_cookie(response, session.id, settings)
    return response


@router.post("/dev/login")
def dev_login(
    body: DevLogin,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_app_settings),
    sessions: SessionStore = Depends(get_session_store),
) -> dict[str, object]:
    if settings.auth_mode != "dev" or not settings.is_development or not is_loopback(request):
        raise HTTPException(404, "Not found")
    email = body.email.strip().lower()
    if email not in settings.allowed_test_users:
        raise HTTPException(403, "Not an allowed test user")
    session = sessions.create("dev:" + email, email, email.split("@")[0], "dev")
    _set_session_cookie(response, session.id, settings)
    return {"authenticated": True, "mode": "dev", "user": {"id": session.user_id, "email": email,
                                                           "name": session.name}}


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    settings: Settings = Depends(get_app_settings),
    sessions: SessionStore = Depends(get_session_store),
) -> Response:
    sessions.delete(request.cookies.get(SESSION_COOKIE))
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, secure=settings.secure_cookies,
                           samesite="lax")
    return response
