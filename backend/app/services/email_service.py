"""Email review orchestration service."""

from app.ai.extraction import extract_suggestions
from app.ai.summarization import summarize_sentences
from app.schemas.email import Review
from app.utils.text import split_unquoted_sentences


class EmailReviewService:
    """Preview possible tasks and summaries from email text."""

    def review(self, body: str) -> Review:
        sentences = split_unquoted_sentences(body)
        suggestions = extract_suggestions(sentences)
        summary = summarize_sentences(sentences, suggestions)
        return Review(
            summary=summary,
            suggestions=suggestions,
            method="local-rules",
        )
