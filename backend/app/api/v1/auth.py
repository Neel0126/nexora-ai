"""Sign-in, sign-out and the protected session endpoint.

GET  /auth/status            public: auth mode and whether Google OAuth is configured
GET  /auth/session           protected: the signed-in user, or 401
GET  /auth/google/login      redirects to Google (AUTH_MODE=google)
GET  /auth/google/callback   Google redirects here; creates the session
POST /auth/dev/login         development only (AUTH_MODE=dev): sign in as a test user
POST /auth/logout            deletes the session; always succeeds
GET  /auth/gmail/status      protected: whether Gmail read-only can be and is connected
GET  /auth/gmail/connect     protected: sends a signed-in Google user to Google to grant Gmail read-only
POST /auth/gmail/disconnect  protected: deletes the stored token and asks Google to revoke it
GET  /auth/calendar/status   protected: whether Calendar read-only can be and is connected
GET  /auth/calendar/connect  protected: sends a signed-in Google user to Google to grant Calendar read-only
POST /auth/calendar/disconnect  protected: deletes the stored token and asks Google to revoke it
GET  /auth/calendar-write/status      protected: whether adding task events can be and is allowed
GET  /auth/calendar-write/connect     protected: sends a signed-in Google user to Google to allow adding task events
POST /auth/calendar-write/disconnect  protected: deletes the stored token and asks Google to revoke it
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
from app.core.token_store import TokenStore
from app.integrations.google_auth import (
    CALENDAR_SCOPE, CALENDAR_WRITE_SCOPE, GMAIL_SCOPE, SIGN_IN_ACCESS_SCOPES, SIGN_IN_SCOPES, GoogleAuthError, build_authorization_url, get_oauth_configuration_status,
    identity_from_id_token,
)
from app.schemas.email import StrictInput

router = APIRouter()
AUTH_PATH = "/api/v1/auth"


class DevLogin(StrictInput):
    email: str = Field(min_length=3, max_length=254)


def get_tokens(request: Request) -> TokenStore:
    return request.app.state.tokens


def _user(identity: CurrentIdentity) -> dict[str, str]:
    return {"id": identity.user_id, "email": identity.email, "name": identity.name}


def _set_session_cookie(response: Response, session_id: str, settings: Settings) -> None:
    response.set_cookie(
        SESSION_COOKIE, session_id, max_age=int(settings.session_ttl_hours * 3600),
        httponly=True, secure=settings.secure_cookies, samesite="lax", path="/",
    )


def _frontend(settings: Settings, error: str | None = None, gmail: str | None = None,
              calendar: str | None = None, calendar_write: str | None = None) -> RedirectResponse:
    url = settings.frontend_url.rstrip("/") + "/"
    if error:
        url += "?" + urlencode({"auth_error": error})
    elif gmail:
        url += "?" + urlencode({"gmail": gmail})
    elif calendar:
        url += "?" + urlencode({"calendar": calendar})
    elif calendar_write:
        url += "?" + urlencode({"calendar_write": calendar_write})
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
    tokens: TokenStore = Depends(get_tokens),
):
    if settings.auth_mode != "google":
        raise HTTPException(404, "Not found")
    if not (settings.google_client_id and settings.google_client_secret):
        return _frontend(settings, "not_configured")
    pending = sessions.start_login()
    if tokens.available:
        # One consent screen lists everything the app will use. The person can untick Gmail or Calendar.
        url = build_authorization_url(
            settings, pending.state, pending.code_verifier, pending.nonce, scopes=SIGN_IN_ACCESS_SCOPES,
            extra={"access_type": "offline", "prompt": "select_account consent"},
        )
    else:
        # No key to encrypt tokens with, so ask for identity only. Nothing could be kept safely.
        url = build_authorization_url(settings, pending.state, pending.code_verifier, pending.nonce)
    response = RedirectResponse(url, status_code=303)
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
    if pending.purpose in ("gmail", "calendar", "calendar_write"):
        return _finish_connect(pending.purpose, request, settings, sessions, pending.user_id, identity, tokens)
    if identity.email not in settings.allowed_test_users:
        return _frontend(settings, "not_allowed")
    session = sessions.create("google:" + identity.subject, identity.email, identity.name, "google")
    _keep_granted_access(request.app.state.tokens, session.user_id, tokens)
    response = _frontend(settings)
    _set_session_cookie(response, session.id, settings)
    return response


SERVICES = {"gmail": GMAIL_SCOPE, "calendar": CALENDAR_SCOPE, "calendar_write": CALENDAR_WRITE_SCOPE}


def _keep_granted_access(store: TokenStore, user_id: str, tokens: dict) -> None:
    """Keep access only for what Google says was granted. Sign-in succeeds either way.

    Google issues one refresh token for the whole grant, so it is stored once per service the
    person kept. Disconnecting one service therefore leaves the other working (see _revoke_unless_shared).
    """
    refresh = tokens.get("refresh_token")
    granted = str(tokens.get("scope", ""))
    if not refresh or not store.available:
        return
    for service, scope in SERVICES.items():
        if service == "calendar_write":
            continue  # asked for separately, never at sign-in
        if scope in granted.split():
            store.save(user_id, str(refresh), granted, service)


def shares_permission(tokens: TokenStore, user_id: str, service: str, stored) -> bool:
    """True when the other service holds the same Google permission, so revoking it would end both."""
    if stored is None:
        return False
    other = tokens.get(user_id, "calendar" if service == "gmail" else "gmail")
    return other is not None and other.refresh_token == stored.refresh_token


def _finish_connect(service, request, settings, sessions, expected_user, identity, tokens):
    """The grant must belong to the account that is signed in right now, and carry the scope asked for."""
    def done(error=None, ok=False):
        return _frontend(settings, error, **({service: "connected"} if ok else {}))  # gmail, calendar or calendar_write

    session = sessions.get(request.cookies.get(SESSION_COOKIE))
    if session is None or session.user_id != expected_user:
        return _frontend(settings, "invalid_state")
    if "google:" + identity.subject != session.user_id:
        return _frontend(settings, f"{service}_wrong_account")
    if SERVICES[service] not in str(tokens.get("scope", "")).split():
        return _frontend(settings, f"{service}_scope_missing")
    refresh = tokens.get("refresh_token")
    store: TokenStore = request.app.state.tokens
    if not refresh or not store.available:
        return _frontend(settings, f"{service}_no_refresh")
    store.save(session.user_id, str(refresh), str(tokens.get("scope", "")), service)
    return done(ok=True)


@router.get("/gmail/status")
def gmail_status(
    identity: CurrentIdentity = Depends(get_current_identity), tokens: TokenStore = Depends(get_tokens),
) -> dict[str, object]:
    google = identity.auth_mode == "google"
    return {
        "available": google and tokens.available,
        "connected": google and tokens.available and tokens.has(identity.user_id),
        "scope": "gmail.readonly",
    }


@router.get("/gmail/connect")
def gmail_connect(
    identity: CurrentIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_app_settings),
    sessions: SessionStore = Depends(get_session_store),
    tokens: TokenStore = Depends(get_tokens),
):
    if identity.auth_mode != "google":
        raise HTTPException(404, "Not found")
    if not (settings.google_client_id and settings.google_client_secret) or not tokens.available:
        return _frontend(settings, "gmail_not_configured")
    pending = sessions.start_login(purpose="gmail", user_id=identity.user_id)
    response = RedirectResponse(
        build_authorization_url(
            settings, pending.state, pending.code_verifier, pending.nonce,
            scopes=(*SIGN_IN_SCOPES, GMAIL_SCOPE),
            extra={"access_type": "offline", "prompt": "consent", "include_granted_scopes": "true",
                   "login_hint": identity.email},
        ),
        status_code=303,
    )
    response.set_cookie(
        OAUTH_STATE_COOKIE, pending.state, max_age=PENDING_LOGIN_MINUTES * 60,
        httponly=True, secure=settings.secure_cookies, samesite="lax", path=AUTH_PATH,
    )
    return response


@router.post("/gmail/disconnect")
def gmail_disconnect(
    request: Request,
    identity: CurrentIdentity = Depends(get_current_identity),
    tokens: TokenStore = Depends(get_tokens),
) -> dict[str, object]:
    """Always removes the local token first, so access ends even if Google cannot be reached."""
    stored = tokens.get(identity.user_id)
    shared = shares_permission(tokens, identity.user_id, "gmail", stored)
    tokens.delete(identity.user_id)
    revoked = bool(stored) and not shared and request.app.state.google_oauth.revoke(stored.refresh_token)
    request.app.state.audit.record(identity.user_id, "disconnected", service="gmail", outcome="revoked" if revoked else "removed locally")
    return {"connected": False, "revoked": revoked, "shared": shared}


@router.get("/calendar/status")
def calendar_status(
    identity: CurrentIdentity = Depends(get_current_identity), tokens: TokenStore = Depends(get_tokens),
) -> dict[str, object]:
    google = identity.auth_mode == "google"
    return {
        "available": google and tokens.available,
        "connected": google and tokens.available and tokens.has(identity.user_id, "calendar"),
        "scope": "calendar.readonly",
        "sample": identity.auth_mode == "dev",
    }


@router.get("/calendar/connect")
def calendar_connect(
    identity: CurrentIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_app_settings),
    sessions: SessionStore = Depends(get_session_store),
    tokens: TokenStore = Depends(get_tokens),
):
    if identity.auth_mode != "google":
        raise HTTPException(404, "Not found")
    if not (settings.google_client_id and settings.google_client_secret) or not tokens.available:
        return _frontend(settings, "calendar_not_configured")
    pending = sessions.start_login(purpose="calendar", user_id=identity.user_id)
    response = RedirectResponse(
        build_authorization_url(
            settings, pending.state, pending.code_verifier, pending.nonce,
            scopes=(*SIGN_IN_SCOPES, CALENDAR_SCOPE),
            # No include_granted_scopes: this token covers Calendar only, so it can be disconnected alone.
            extra={"access_type": "offline", "prompt": "consent", "login_hint": identity.email},
        ),
        status_code=303,
    )
    response.set_cookie(
        OAUTH_STATE_COOKIE, pending.state, max_age=PENDING_LOGIN_MINUTES * 60,
        httponly=True, secure=settings.secure_cookies, samesite="lax", path=AUTH_PATH,
    )
    return response


@router.post("/calendar/disconnect")
def calendar_disconnect(
    request: Request,
    identity: CurrentIdentity = Depends(get_current_identity),
    tokens: TokenStore = Depends(get_tokens),
) -> dict[str, object]:
    """Removes the local token first, so access ends even if Google cannot be reached."""
    stored = tokens.get(identity.user_id, "calendar")
    shared = shares_permission(tokens, identity.user_id, "calendar", stored)
    tokens.delete(identity.user_id, "calendar")
    revoked = bool(stored) and not shared and request.app.state.google_oauth.revoke(stored.refresh_token)
    request.app.state.audit.record(identity.user_id, "disconnected", service="calendar", outcome="revoked" if revoked else "removed locally")
    return {"connected": False, "revoked": revoked, "shared": shared}


def _calendar_write_available(identity: CurrentIdentity, tokens: TokenStore) -> bool:
    return identity.auth_mode == "dev" or (identity.auth_mode == "google" and tokens.available)


@router.get("/calendar-write/status")
def calendar_write_status(
    identity: CurrentIdentity = Depends(get_current_identity), tokens: TokenStore = Depends(get_tokens),
) -> dict[str, object]:
    sample = identity.auth_mode == "dev"
    return {
        "available": _calendar_write_available(identity, tokens),
        "connected": sample or (identity.auth_mode == "google" and tokens.available
                                and tokens.has(identity.user_id, "calendar_write")),
        "scope": "calendar.app.created",
        "sample": sample,
    }


@router.get("/calendar-write/connect")
def calendar_write_connect(
    identity: CurrentIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_app_settings),
    sessions: SessionStore = Depends(get_session_store),
    tokens: TokenStore = Depends(get_tokens),
):
    if identity.auth_mode != "google":
        raise HTTPException(404, "Not found")
    if not (settings.google_client_id and settings.google_client_secret) or not tokens.available:
        return _frontend(settings, "calendar_write_not_configured")
    pending = sessions.start_login(purpose="calendar_write", user_id=identity.user_id)
    response = RedirectResponse(
        build_authorization_url(
            settings, pending.state, pending.code_verifier, pending.nonce,
            scopes=(*SIGN_IN_SCOPES, CALENDAR_WRITE_SCOPE),
            # Its own token, so it can be switched off without touching Gmail or the read-only Calendar.
            extra={"access_type": "offline", "prompt": "consent", "login_hint": identity.email},
        ),
        status_code=303,
    )
    response.set_cookie(
        OAUTH_STATE_COOKIE, pending.state, max_age=PENDING_LOGIN_MINUTES * 60,
        httponly=True, secure=settings.secure_cookies, samesite="lax", path=AUTH_PATH,
    )
    return response


@router.post("/calendar-write/disconnect")
def calendar_write_disconnect(
    request: Request,
    identity: CurrentIdentity = Depends(get_current_identity),
    tokens: TokenStore = Depends(get_tokens),
) -> dict[str, object]:
    """Removes the local token first. Events already added stay in Google Calendar until the person removes them."""
    stored = tokens.get(identity.user_id, "calendar_write")
    tokens.delete(identity.user_id, "calendar_write")
    revoked = bool(stored) and request.app.state.google_oauth.revoke(stored.refresh_token)
    request.app.state.audit.record(identity.user_id, "disconnected", service="calendar_write", outcome="revoked" if revoked else "removed locally")
    return {"connected": False, "revoked": revoked}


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
