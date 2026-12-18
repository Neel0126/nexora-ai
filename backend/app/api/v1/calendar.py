"""Read-only calendar endpoints."""

from datetime import date
from fastapi import APIRouter, Query

from app.integrations.google_calendar import GoogleCalendarClient
from app.schemas.briefing import CalendarEventSummary

router = APIRouter()


@router.get("/events", response_model=list[CalendarEventSummary])
def list_events(
    local_date: date = Query(default_factory=date.today),
) -> list[CalendarEventSummary]:
    """Return read-only calendar events for the requested local date."""
    client = GoogleCalendarClient()
    return client.list_events_for_day(local_date)
