"""Preview only. Confirmations use the separate task API."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.dependencies import CurrentUser, get_email_review_service, get_task_service
from app.schemas.email import Email, Review
from app.services.email_service import EmailReviewService, ReviewUnavailable
from app.services.task_service import TaskService

router = APIRouter()


@router.post("/review", response_model=Review)
def review_email(
    email: Email, request: Request, user: CurrentUser,
    service: EmailReviewService = Depends(get_email_review_service),
    tasks: TaskService = Depends(get_task_service),
) -> Review:
    rejections = request.app.state.rejections
    try:
        review = service.review(
            email.body, email.source_type, email.source_message_id, email.external_processing_consent,
            email.received_at, email.time_zone,
            known_tasks=tasks.list_tasks(user),
            rejected_lookup=lambda kind, message: rejections.ids_for_message(user, kind, message),
            sender=email.sender, subject=email.subject,
        )
    except ReviewUnavailable:
        raise HTTPException(503, "Email review unavailable") from None
    # Counts and the method only. Never the text, the sentences or the participants.
    request.app.state.audit.record(
        user, "email_reviewed", source_type=email.source_type, method=review.method,
        suggestions=len(review.suggestions), consent_used=email.external_processing_consent and review.method != "local-rules")
    return review
