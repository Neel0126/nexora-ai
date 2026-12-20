"""Protected inbox endpoints.

A Google user who connected Gmail sees real messages (``source: "gmail"``). Everyone else
sees the synthetic fixtures (``source: "fixture"``). When Gmail permission has expired or
was revoked the API answers 409 ``gmail_reconnect_required``; the UI shows Reconnect.
"""

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request

from app.core.dependencies import CurrentUser, get_inbox
from app.integrations.fake_inbox import FakeInbox, InboxMessage, InboxMessageSummary
from app.integrations.gmail import GmailInbox, GmailReconnectRequired, GmailUnavailable

router = APIRouter()


@router.get("/messages", response_model=list[InboxMessageSummary])
def list_messages(
    request: Request, user: CurrentUser,
    max_results: int = Query(default=10, ge=1, le=50), inbox: FakeInbox | GmailInbox = Depends(get_inbox),
) -> list[InboxMessageSummary]:
    try:
        messages = inbox.list_recent_messages(max_results)
    except GmailReconnectRequired:
        raise HTTPException(409, "gmail_reconnect_required") from None
    except GmailUnavailable:
        raise HTTPException(502, "gmail_unavailable") from None
    request.app.state.audit.record(user, "inbox_listed", count=len(messages), source_type=inbox.source)
    return messages


@router.get("/messages/{message_id}", response_model=InboxMessage)
def get_message(
    request: Request, user: CurrentUser,
    message_id: str = Path(min_length=1, max_length=160, pattern=r"^[a-zA-Z0-9._:@+-]+$"),
    inbox: FakeInbox | GmailInbox = Depends(get_inbox),
) -> InboxMessage:
    try:
        message = inbox.get_message(message_id)
    except GmailReconnectRequired:
        raise HTTPException(409, "gmail_reconnect_required") from None
    except GmailUnavailable:
        raise HTTPException(502, "gmail_unavailable") from None
    if message is None:
        raise HTTPException(404, "Message not found")
    request.app.state.audit.record(user, "message_read", message_id=message_id, source_type=inbox.source)
    return message
