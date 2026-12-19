"""Daily briefing endpoint."""

from datetime import date
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query

from app.ai.providers.gemini import GeminiError
from app.core.dependencies import CurrentUser, get_briefing_ai, get_briefing_service, get_calendar
from app.schemas.briefing import AiSummaryRequest, AiSummaryResponse, BriefingResponse
from app.services.briefing_ai import gemini_summary
from app.services.briefing_service import BriefingService
from app.utils.dates import DEFAULT_TIME_ZONE

router = APIRouter()


def zone_or_422(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except Exception:
        raise HTTPException(422, "Unknown time zone") from None


@router.get("/today", response_model=BriefingResponse)
def get_today_briefing(
    user: CurrentUser,
    local_date: date = Query(default_factory=date.today),
    time_zone: str = Query(default=DEFAULT_TIME_ZONE, max_length=64),
    service: BriefingService = Depends(get_briefing_service),
    calendar=Depends(get_calendar),
) -> BriefingResponse:
    """The day's events and free time (when a calendar is connected) and the user's tasks by urgency."""
    return service.build_briefing(local_date=local_date, user_id=user, calendar=calendar, zone=zone_or_422(time_zone))


@router.post("/ai-summary", response_model=AiSummaryResponse)
def write_ai_summary(
    payload: AiSummaryRequest,
    user: CurrentUser,
    local_date: date = Query(default_factory=date.today),
    time_zone: str = Query(default=DEFAULT_TIME_ZONE, max_length=64),
    service: BriefingService = Depends(get_briefing_service),
    calendar=Depends(get_calendar),
    ai=Depends(get_briefing_ai),
) -> AiSummaryResponse:
    """A Gemini-written summary of the day. It runs only with the person's explicit consent and never in the
    background. If it cannot run or fails, the answer says why and the page keeps the local summary."""
    if ai is None:
        return AiSummaryResponse(fallback_reason="not_available")
    if not payload.external_processing_consent:
        return AiSummaryResponse(fallback_reason="consent_required")
    zone = zone_or_422(time_zone)
    briefing = service.build_briefing(local_date=local_date, user_id=user, calendar=calendar, zone=zone)
    try:
        return AiSummaryResponse(summary=gemini_summary(ai, briefing, zone), source="gemini")
    except GeminiError:
        return AiSummaryResponse(fallback_reason="provider_failed")
