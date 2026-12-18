"""Schemas for local and AI-assisted email review."""

from pydantic import BaseModel, ConfigDict, Field

EXAMPLE = """Hello Alex,
The project review is scheduled for Friday.
Please send the slides by Thursday.
Can you confirm your availability today?"""


class Email(BaseModel):
    """Email body submitted for action-item review."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    body: str = Field(min_length=1, max_length=20000, examples=[EXAMPLE])


class Suggestion(BaseModel):
    """Candidate action item extracted from a source sentence."""

    title: str = Field(min_length=1, max_length=300)
    source_sentence: str
    deadline_text: str | None


class Review(BaseModel):
    """Summary and extracted task suggestions for an email."""

    summary: str
    suggestions: list[Suggestion]
    method: str = "local-rules"
