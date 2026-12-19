"""Read-only calendar events for one day. Never implies a successful sync when there is no calendar."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.v1.briefing import zone_or_422
from app.core.dependencies import get_calendar
from app.integrations.google_calendar import CalendarReconnectRequired, CalendarUnavailable
from app.schemas.briefing import CalendarEventSummary
from app.utils.dates import DEFAULT_TIME_ZONE

router = APIRouter()


@router.get("/events", response_model=list[CalendarEventSummary])
def list_events(
    local_date: date = Query(default_factory=date.today),
    time_zone: str = Query(default=DEFAULT_TIME_ZONE, max_length=64),
    calendar=Depends(get_calendar),
) -> list[CalendarEventSummary]:
    if calendar is None:
        raise HTTPException(503, "Calendar is not connected")
    try:
        return calendar.list_events_for_day(local_date, zone_or_422(time_zone))
    except CalendarReconnectRequired:
        raise HTTPException(409, "calendar_reconnect_required") from None
    except CalendarUnavailable:
        raise HTTPException(502, "calendar_unavailable") from None
