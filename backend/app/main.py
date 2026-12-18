"""FastAPI application entry point for Productivity Copilot."""

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.dependencies import get_email_review_service
from app.database.mongodb import get_database_status
from app.schemas.email import Email, Review
from app.services.email_service import EmailReviewService


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(title=settings.app_name, version=settings.app_version)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(api_router, prefix=settings.api_v1_prefix)

    @application.get("/health", tags=["health"])
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "version": settings.app_version,
            "database": get_database_status(),
        }

    # Preserve the initial milestone route alongside /api/v1/emails/review.
    @application.post("/api/email/review", response_model=Review, tags=["emails"])
    def legacy_review(
        email: Email,
        response: Response,
        service: EmailReviewService = Depends(get_email_review_service),
    ) -> Review:
        """Preview possible tasks from English text. Verify suggestions before use."""
        response.headers["Cache-Control"] = "no-store"
        return service.review(email.body)

    return application


app = create_app()
