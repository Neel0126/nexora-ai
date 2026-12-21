"""The Activity history: what Nexora read, what you agreed to and what changed.

GET  /activity          your recent events, newest first
POST /activity/consent  records that you switched an AI option on or off in Settings
"""

from typing import Literal

from fastapi import APIRouter, Query, Request

from app.core.dependencies import CurrentUser
from app.schemas.email import StrictInput

router = APIRouter()


class ConsentChange(StrictInput):
    scope: Literal["email_review", "daily_summary"]
    granted: bool


@router.get("")
def list_activity(request: Request, user: CurrentUser, limit: int = Query(default=100, ge=1, le=500)) -> dict[str, object]:
    return {"events": request.app.state.audit.list(user, limit)}


@router.post("/consent", status_code=204)
def record_consent(change: ConsentChange, request: Request, user: CurrentUser) -> None:
    request.app.state.audit.record(user, "consent_changed", scope=change.scope, granted=change.granted)
