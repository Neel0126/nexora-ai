"""Daily briefing endpoint."""

from datetime import date
from fastapi import APIRouter, Depends, Query

from app.core.dependencies import CurrentUser, get_briefing_service
from app.schemas.briefing import BriefingResponse
from app.services.briefing_service import BriefingService

router = APIRouter()


@router.get("/today", response_model=BriefingResponse)
def get_today_briefing(
    user: CurrentUser,
    local_date: date = Query(default_factory=date.today),
    service: BriefingService = Depends(get_briefing_service),
) -> BriefingResponse:
    """Combine upcoming schedule events and confirmed tasks for the requested local date."""
    return service.build_briefing(local_date=local_date, user_id=user)
