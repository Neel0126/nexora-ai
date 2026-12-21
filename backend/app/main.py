"""FastAPI entry point for the local Nexora workspace."""

from pathlib import Path
import time
import uuid

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pymongo.errors import PyMongoError
from cryptography.fernet import Fernet
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1 import api_router, public_router
from app.api.v1.emails import review_email
from app.core.config import Settings
from app.core import logs
from app.core.dependencies import get_current_user
from app.core.rate_limit import RateLimiter, client_address
from app.core.sessions import SessionStore
from app.core.token_store import TokenStore
from app.database.mongodb import build_state_store, build_task_repository
from app.integrations.fake_inbox import FakeInbox
from app.integrations.google_auth import GoogleOAuthClient
from app.schemas.email import Review
from app.services.audit import AuditLog, RejectionStore


class ErrorResponse(BaseModel):
    detail: str


CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


def create_app(settings: Settings | None = None, check_production: bool | None = None) -> FastAPI:
    """A real start (no settings passed) refuses an unsafe production configuration. Tests can ask for the check."""
    if check_production is None:
        check_production = settings is None
    settings = settings or Settings()
    if check_production and (problems := settings.production_problems()):
        raise RuntimeError("Unsafe production configuration:\n- " + "\n- ".join(problems))
    logs.configure(not settings.is_development)
    limiter = RateLimiter() if settings.rate_limit_enabled else None
    if not settings.is_development and settings.trusted_proxy_count == 0:
        logs.log.warning("TRUSTED_PROXY_COUNT is 0. Behind a reverse proxy every visitor would share one rate limit.")
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        # The interactive docs and schema list every route. They stay off on a public address.
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        openapi_url="/openapi.json" if settings.is_development else None,
        responses={422: {"model": ErrorResponse, "description": "Invalid request"}},
    )
    application.state.settings = settings
    application.state.tasks, application.state.storage = build_task_repository(settings)
    state_store = build_state_store(application.state.tasks)
    application.state.sessions = SessionStore(settings.session_ttl_hours, state_store)
    application.state.google_oauth = GoogleOAuthClient()
    application.state.inbox = FakeInbox()
    application.state.audit = AuditLog()
    application.state.rejections = RejectionStore()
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
        TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts or ["localhost", "127.0.0.1", "testserver"]
    )

    @application.middleware("http")
    async def protect_data(request: Request, call_next):
        started, request_id = time.monotonic(), uuid.uuid4().hex[:16]  # never trust a client-chosen id
        failure = None
        path = request.url.path
        origin = request.headers.get("origin")
        who = client_address(request.client.host if request.client else None,
                             request.headers.get("x-forwarded-for"), settings.trusted_proxy_count)
        wait = limiter.check(who, path) if limiter else 0
        if wait:
            response = JSONResponse({"detail": "rate_limited"}, status_code=429, headers={"Retry-After": str(wait)})
        elif request.method in {"POST", "PATCH", "DELETE"} and origin and origin not in settings.cors_origins:
            response = JSONResponse({"detail": "Origin not allowed"}, status_code=403)
        else:
            try:
                response = await call_next(request)
            except PyMongoError as exc:
                failure = type(exc).__name__
                # The database went away. Say so plainly, without driver text, so the UI can offer a retry.
                response = JSONResponse({"detail": "storage_unavailable"}, status_code=503)
            except Exception as exc:
                failure = type(exc).__name__
                # Do not forward exceptions containing untrusted email or provider text.
                response = JSONResponse({"detail": "Request failed"}, status_code=500)
        if path.startswith("/assets/") and response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"  # file names carry a content hash
        else:
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Request-ID"] = request_id
        if not path.startswith(("/api/", "/health")):
            response.headers["Content-Security-Policy"] = CSP
        if settings.secure_cookies:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        logs.request_line(request_id, request.method, path, response.status_code, started, failure)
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
        if not settings.is_development:
            database = {"driver": database.get("driver")}  # no database names or warnings on a public address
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

    dist = settings.frontend_dist_path
    if dist is not None:
        _serve_frontend(application, dist)
    return application


def _serve_frontend(application: FastAPI, dist: Path) -> None:
    """Serve the built app and send every other page to index.html, so the page and API share one origin."""
    root = dist.resolve()

    @application.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path.startswith(("api/", "health")) or path in {"api", "openapi.json", "docs", "redoc"}:
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        target = (root / path).resolve()
        if path and target.is_file() and root in target.parents:  # a real file inside the build, never outside it
            return FileResponse(target)
        return FileResponse(root / "index.html")


app = create_app()
