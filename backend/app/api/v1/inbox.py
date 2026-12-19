"""Protected inbox endpoints. Week 2 serves synthetic fixtures; Week 3 swaps in Gmail."""

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from app.core.dependencies import get_inbox
from app.integrations.fake_inbox import FakeInbox, InboxMessage, InboxMessageSummary

router = APIRouter()


@router.get("/messages", response_model=list[InboxMessageSummary])
def list_messages(
    max_results: int = Query(default=10, ge=1, le=50), inbox: FakeInbox = Depends(get_inbox),
) -> list[InboxMessageSummary]:
    return inbox.list_recent_messages(max_results)


@router.get("/messages/{message_id}", response_model=InboxMessage)
def get_message(
    message_id: str = Path(min_length=1, max_length=160, pattern=r"^[a-zA-Z0-9._:@+-]+$"),
    inbox: FakeInbox = Depends(get_inbox),
) -> InboxMessage:
    message = inbox.get_message(message_id)
    if message is None:
        raise HTTPException(404, "Message not found")
    return message
