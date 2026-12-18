"""Email review and Gmail sync endpoints."""

from fastapi import APIRouter, Depends, Response

from app.core.dependencies import get_email_review_service
from app.schemas.email import Email, Review
from app.services.email_service import EmailReviewService

router = APIRouter()


@router.post("/review", response_model=Review)
def review_email(
    email: Email,
    response: Response,
    service: EmailReviewService = Depends(get_email_review_service),
) -> Review:
    """Preview possible tasks from English text. Verify suggestions before use."""
    response.headers["Cache-Control"] = "no-store"
    return service.review(email.body)
