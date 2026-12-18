"""Reserved read-only endpoint. Never imply a successful calendar sync."""

from datetime import date

from fastapi import APIRouter, HTTPException, Query

from app.schemas.briefing import CalendarEventSummary

router = APIRouter()


@router.get("/events", response_model=list[CalendarEventSummary])
def list_events(local_date: date = Query(default_factory=date.today)) -> list[CalendarEventSummary]:
    raise HTTPException(503, "Calendar is not connected")
