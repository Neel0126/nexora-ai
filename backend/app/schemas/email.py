"""Validated review input, provider candidates and traceable API output."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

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


class StrictInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class Email(StrictInput):
    body: Sentence = Field(examples=[EXAMPLE])
    source_type: EmailSource = "paste"
    source_message_id: SourceId | None = None
    # Week 5 adds the consent screen. Until the user agrees, review stays local.
    external_processing_consent: bool = False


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


class Review(StrictInput):
    summary: str = Field(max_length=400)
    suggestions: list[Suggestion] = Field(max_length=MAX_SUGGESTIONS)
    method: SourceId
    # Set when an external provider was configured but local rules produced this review.
    fallback_reason: FallbackReason | None = None
