"""Synthetic inbox for UI work while Google access is not ready.

The response fields match what the Week 3 read-only Gmail client will return, so the
frontend can switch sources without changes. Every response is labelled ``fixture``.
"""

import json
from pathlib import Path

from pydantic import BaseModel

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "inbox.json"
SNIPPET_LENGTH = 120


class InboxMessageSummary(BaseModel):
    id: str
    thread_id: str
    sender: str
    subject: str
    snippet: str
    received_at: str
    source: str = "fixture"


class InboxMessage(InboxMessageSummary):
    body: str


class FakeInbox:
    source = "fixture"

    def __init__(self, path: Path = FIXTURES) -> None:
        raw = json.loads(path.read_text(encoding="utf-8"))
        self._messages = [
            InboxMessage(
                id=item["id"], thread_id=item["thread_id"], sender=item["from"],
                subject=item["subject"], received_at=item["received_at"], body=item["body"],
                snippet=" ".join(item["body"].split())[:SNIPPET_LENGTH],
            )
            for item in raw
        ]

    def list_recent_messages(self, max_results: int = 10) -> list[InboxMessageSummary]:
        newest = sorted(self._messages, key=lambda m: m.received_at, reverse=True)[:max_results]
        return [InboxMessageSummary(**m.model_dump(exclude={"body"})) for m in newest]

    def get_message(self, message_id: str) -> InboxMessage | None:
        return next((m for m in self._messages if m.id == message_id), None)
