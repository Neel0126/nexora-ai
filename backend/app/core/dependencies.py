"""HTTP composition root.

How the backend obtains the signed-in user ID:
- AUTH_MODE=google: the HttpOnly ``nexora_session`` cookie names a server-side session
  created after Google sign-in. The user ID is ``google:<sub>``.
- AUTH_MODE=dev (development only): the same session cookie, created by the dev login
  for an allowlisted test email. The user ID is ``dev:<email>``.
- AUTH_MODE=local (development default): loopback requests share ``local-user``.
Email text, model output and client-supplied IDs never choose the user.
"""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.ai.providers.base import AIProvider
from app.ai.providers.gemini import GeminiProvider
from app.ai.providers.local import LocalProvider
from app.core.config import Settings
from app.core.sessions import SESSION_COOKIE, Session, SessionStore
from app.integrations.fake_inbox import FakeInbox
from app.integrations.gmail import GmailInbox
from app.integrations.google_calendar import GoogleCalendarClient, SampleCalendar
from app.integrations.google_calendar_write import GoogleCalendarWriter, SampleCalendarWriter
from app.repositories.task_repository import TaskRepository
from app.services.briefing_service import BriefingService
from app.services.email_service import EmailReviewService
from app.services.audit import AuditLog, RejectionStore
from app.services.task_service import TaskService

LOOPBACK = {"127.0.0.1", "::1", "testclient"}
LOCAL_USER = "local-user"


@dataclass(frozen=True)
class CurrentIdentity:
    user_id: str
    email: str
    name: str
    auth_mode: str


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_session_store(request: Request) -> SessionStore:
    return request.app.state.sessions


def is_loopback(request: Request) -> bool:
    return bool(request.client) and request.client.host in LOOPBACK


def get_current_identity(
    request: Request,
    settings: Settings = Depends(get_app_settings),
    sessions: SessionStore = Depends(get_session_store),
) -> CurrentIdentity:
    mode = settings.auth_mode
    if mode == "local":
        if not settings.is_development or not is_loopback(request):
            raise HTTPException(401, "Authentication required")
        return CurrentIdentity(LOCAL_USER, "", "Local user", mode)
    if mode == "dev" and not is_loopback(request):
        raise HTTPException(401, "Authentication required")
    session: Session | None = sessions.get(request.cookies.get(SESSION_COOKIE))
    if session is None or session.provider != mode:
        raise HTTPException(401, "Authentication required")
    return CurrentIdentity(session.user_id, session.email, session.name, mode)


def get_current_user(identity: CurrentIdentity = Depends(get_current_identity)) -> str:
    return identity.user_id


CurrentUser = Annotated[str, Depends(get_current_user)]


def get_task_repository(request: Request) -> TaskRepository:
    return request.app.state.tasks


def get_inbox(
    request: Request, identity: CurrentIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_app_settings),
) -> FakeInbox | GmailInbox:
    """Real Gmail for a Google user who connected it. Everyone else gets labelled fixtures."""
    tokens = request.app.state.tokens
    if identity.auth_mode == "google" and tokens.available and tokens.has(identity.user_id):
        return GmailInbox(settings, request.app.state.google_oauth, tokens, identity.user_id,
                          request.app.state.gmail_transport)
    return request.app.state.inbox


def get_calendar(
    request: Request, identity: CurrentIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_app_settings),
) -> GoogleCalendarClient | SampleCalendar | None:
    """The user's own Google Calendar if connected. Test users in dev mode get labelled samples.
    Everyone else has no calendar, and nothing pretends otherwise."""
    tokens = request.app.state.tokens
    if identity.auth_mode == "google" and tokens.available and tokens.has(identity.user_id, "calendar"):
        return GoogleCalendarClient(settings, request.app.state.google_oauth, tokens, identity.user_id,
                                    request.app.state.calendar_transport)
    if identity.auth_mode == "dev":
        return SampleCalendar()
    return None


def get_calendar_writer(
    request: Request, identity: CurrentIdentity = Depends(get_current_identity),
    settings: Settings = Depends(get_app_settings),
) -> GoogleCalendarWriter | SampleCalendarWriter | None:
    """Only a person who chose "Let Nexora add events" has a writer. Test users get a labelled stand-in
    that sends nothing anywhere."""
    tokens = request.app.state.tokens
    if identity.auth_mode == "google" and tokens.available and tokens.has(identity.user_id, "calendar_write"):
        return GoogleCalendarWriter(settings, request.app.state.google_oauth, tokens, identity.user_id,
                                    request.app.state.calendar_transport)
    if identity.auth_mode == "dev":
        return SampleCalendarWriter()
    return None


def get_briefing_ai(settings: Settings = Depends(get_app_settings)) -> GeminiProvider | None:
    """Gemini for the daily summary, only where the server is set up for it. The person's consent is checked per request."""
    if settings.review_provider == "gemini" and settings.gemini_api_key:
        return GeminiProvider(settings)
    return None


def get_review_provider(settings: Settings = Depends(get_app_settings)) -> AIProvider:
    if settings.review_provider == "gemini" and settings.gemini_api_key:
        return GeminiProvider(settings)
    return LocalProvider()


def get_email_review_service(provider: AIProvider = Depends(get_review_provider)) -> EmailReviewService:
    return EmailReviewService(provider)


def get_task_service(repository: TaskRepository = Depends(get_task_repository)) -> TaskService:
    return TaskService(repository)


def get_audit(request: Request) -> AuditLog:
    return request.app.state.audit


def get_rejections(request: Request) -> RejectionStore:
    return request.app.state.rejections


def get_briefing_service(
    request: Request, task_service: TaskService = Depends(get_task_service),
) -> BriefingService:
    return BriefingService(task_service, request.app.state.rejections)
