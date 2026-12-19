"""Preview only. Confirmations use the separate task API."""

from fastapi import APIRouter, Depends, HTTPException

from app.core.dependencies import get_email_review_service
from app.schemas.email import Email, Review
from app.services.email_service import EmailReviewService, ReviewUnavailable

router = APIRouter()


@router.post("/review", response_model=Review)
def review_email(email: Email, service: EmailReviewService = Depends(get_email_review_service)) -> Review:
    try:
        return service.review(
            email.body, email.source_type, email.source_message_id, email.external_processing_consent,
            email.received_at, email.time_zone,
        )
    except ReviewUnavailable:
        raise HTTPException(503, "Email review unavailable") from None
