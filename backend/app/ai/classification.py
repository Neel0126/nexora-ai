"""Email intent classification helpers."""

from app.schemas.email import Candidate


def classify_email(suggestions: list[Candidate]) -> str:
    """Classify an email as actionable or informational based on extracted items."""
    return "actionable" if suggestions else "informational"
