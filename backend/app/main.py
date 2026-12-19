"""FastAPI entry point for the local Nexora workspace."""

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from cryptography.fernet import Fernet
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1 import api_router, public_router
from app.api.v1.emails import review_email
from app.core.config import Settings
from app.core.dependencies import get_current_user
from app.core.sessions import SessionStore
from app.core.token_store import TokenStore
from app.database.mongodb import build_state_store, build_task_repository
from app.integrations.fake_inbox import FakeInbox
from app.integrations.google_auth import GoogleOAuthClient
from app.schemas.email import Review


class ErrorResponse(BaseModel):
    detail: str


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        responses={422: {"model": ErrorResponse, "description": "Invalid request"}},
    )
    application.state.settings = settings
    application.state.tasks, application.state.storage = build_task_repository(settings)
    state_store = build_state_store(application.state.tasks)
    application.state.sessions = SessionStore(settings.session_ttl_hours, state_store)
    application.state.google_oauth = GoogleOAuthClient()
    application.state.inbox = FakeInbox()
    key = settings.token_encryption_key or (Fernet.generate_key().decode() if settings.is_development else "")
    # Tokens are saved only with a configured key. A key made up at start could not decrypt them later.
    application.state.tokens = TokenStore(key, state_store if settings.token_encryption_key else None)
    application.state.gmail_transport = None  # tests inject an httpx transport
    application.state.calendar_transport = None

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_credentials=True,
        allow_headers=["Content-Type"],
    )
    application.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    @application.middleware("http")
    async def protect_data(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method in {"POST", "PATCH", "DELETE"} and origin and origin not in settings.cors_origins:
            response = JSONResponse({"detail": "Origin not allowed"}, status_code=403)
        else:
            try:
                response = await call_next(request)
            except PyMongoError:
                # The database went away. Say so plainly, without driver text, so the UI can offer a retry.
                response = JSONResponse({"detail": "storage_unavailable"}, status_code=503)
            except Exception:
                # Do not forward exceptions containing untrusted email or provider text.
                response = JSONResponse({"detail": "Request failed"}, status_code=500)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @application.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        # Pydantic errors normally include the original input and arbitrary extra keys.
        return JSONResponse({"detail": "Invalid request"}, status_code=422)

    application.include_router(public_router, prefix=settings.api_v1_prefix)
    protected = [Depends(get_current_user)]
    application.include_router(api_router, prefix=settings.api_v1_prefix, dependencies=protected)
    application.add_api_route(
        "/api/email/review", review_email, methods=["POST"], response_model=Review,
        dependencies=protected, tags=["emails"], deprecated=True,
    )

    @application.get("/health", tags=["health"])
    def health() -> dict[str, object]:
        database = dict(application.state.storage)
        ping = getattr(application.state.tasks, "ping", None)
        if ping is not None:
            try:
                ping()
                database["reachable"] = True
            except Exception:
                database["reachable"] = False
        # The server is up either way. A dead database is reported here and as 503 on data requests.
        return {"status": "ok" if database.get("reachable", True) else "degraded",
                "version": settings.app_version, "database": database}

    return application


app = create_app()
