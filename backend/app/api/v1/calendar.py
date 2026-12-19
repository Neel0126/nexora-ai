"""Read-only calendar events for one day. Never implies a successful sync when there is no calendar."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.v1.briefing import zone_or_422
from app.core.dependencies import get_calendar
from app.integrations.google_calendar import MAX_RANGE_DAYS, CalendarReconnectRequired, CalendarUnavailable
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


@router.get("/range", response_model=list[CalendarEventSummary])
def list_events_in_range(
    first: date = Query(),
    last: date = Query(description="Last day to include"),
    time_zone: str = Query(default=DEFAULT_TIME_ZONE, max_length=64),
    calendar=Depends(get_calendar),
) -> list[CalendarEventSummary]:
    """Read-only events for up to six weeks, for the month view. Same errors as /events."""
    if last < first or (last - first).days >= MAX_RANGE_DAYS:
        raise HTTPException(422, "Invalid request")
    if calendar is None:
        raise HTTPException(503, "Calendar is not connected")
    try:
        return calendar.list_events_between(first, last + timedelta(days=1), zone_or_422(time_zone))
    except CalendarReconnectRequired:
        raise HTTPException(409, "calendar_reconnect_required") from None
    except CalendarUnavailable:
        raise HTTPException(502, "calendar_unavailable") from None
