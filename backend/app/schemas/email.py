"""Validated review input, provider candidates and traceable API output."""

from datetime import date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

from app.schemas.insights import Category, Urgency

EXAMPLE = """Hello Alex,
The project review is scheduled for Friday.
Please send the slides by Thursday.
Can you confirm your availability today?"""

MAX_BODY = 20_000
MAX_SUGGESTIONS = 100
Title = Annotated[str, Field(min_length=1, max_length=300)]
Sentence = Annotated[str, Field(min_length=1, max_length=MAX_BODY)]
Deadline = Annotated[str, Field(min_length=1, max_length=120)]
SourceId = Annotated[str, Field(min_length=1, max_length=160, pattern=r"^[a-zA-Z0-9._:@+-]+$")]
EmailSource = Literal["paste", "email"]
FallbackReason = Literal["consent_required", "provider_failed"]


def _check_date(value: str) -> str:
    date.fromisoformat(value)  # rejects impossible dates such as 2026-02-31
    return value


# A calendar date with no time or zone, so it never shifts between zones.
DueDate = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$"), AfterValidator(_check_date)]


class StrictInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class Email(StrictInput):
    body: Sentence = Field(examples=[EXAMPLE])
    source_type: EmailSource = "paste"
    source_message_id: SourceId | None = None
    # An external model sees the email only when the user has agreed (Settings). Otherwise review stays local.
    external_processing_consent: bool = False
    # When the message arrived (ISO 8601 with offset) and the user's IANA time zone. Dates such as
    # "tomorrow" resolve against these. Missing values mean now, in the default zone.
    received_at: str | None = Field(default=None, max_length=40)
    time_zone: str | None = Field(default=None, max_length=64)
    # Who sent it, as the inbox shows it. Used only to name participants in an event preview, never stored.
    sender: str | None = Field(default=None, max_length=200)
    subject: str | None = Field(default=None, max_length=200)

    @field_validator("received_at")
    @classmethod
    def _received(cls, value: str | None) -> str | None:
        if value is not None:
            datetime.fromisoformat(value)
        return value

    @field_validator("time_zone")
    @classmethod
    def _zone(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                ZoneInfo(value)
            except Exception:
                raise ValueError("Unknown time zone") from None
        return value


class Candidate(StrictInput):
    """Providers cannot assign identity or authorize a task."""

    title: Title
    source_sentence: Sentence
    deadline_text: Deadline | None


class ProviderReview(StrictInput):
    summary: str = Field(max_length=400)
    suggestions: list[Candidate] = Field(max_length=MAX_SUGGESTIONS)


class Suggestion(Candidate):
    source_type: EmailSource
    source_message_id: SourceId
    suggestion_id: SourceId
    # Resolved from deadline_text only when the phrase is clear. None means the user must confirm it.
    due_date: DueDate | None = None
    # Labels suggested by local rules. The person can change both before or after adding the task.
    category: Category = "uncertain"
    urgency: Urgency = "uncertain"


class DateChange(BaseModel):
    """A definite change of date found in a later email. Nothing is changed until the person accepts it."""

    suggestion_id: SourceId
    task_id: str
    task_title: str
    current_deadline_text: str | None
    current_due_date: DueDate | None
    task_source_sentence: Sentence | None
    proposed_deadline_text: str
    proposed_due_date: DueDate | None
    source_sentence: Sentence


class EventPreview(BaseModel):
    """What an email says about a meeting. A preview only: nothing is added to any calendar."""

    title: str
    date: DueDate | None = None
    start_time: str | None = None  # HH:MM as written, in the time zone the email names or the user's
    end_time: str | None = None
    time_text: str
    location: str | None = None
    participants: list[str] = Field(default_factory=list)
    source_sentence: Sentence


class Review(StrictInput):
    summary: str = Field(max_length=400)
    suggestions: list[Suggestion] = Field(max_length=MAX_SUGGESTIONS)
    method: SourceId
    # Set when an external provider was configured but local rules produced this review.
    fallback_reason: FallbackReason | None = None
    # Definite date changes for tasks already saved, an event the email describes, and suggestions the person
    # rejected earlier. All three are empty for an ordinary email.
    date_changes: list[DateChange] = Field(default_factory=list)
    event: EventPreview | None = None
    rejected_ids: list[str] = Field(default_factory=list)
