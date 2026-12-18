"""Deterministic, offline review provider."""

from app.ai.extraction import extract_suggestions
from app.ai.summarization import summarize_sentences
from app.schemas.email import ProviderReview


class LocalProvider:
    name = "local-rules"
    external = False

    def review(self, sentences: list[str]) -> ProviderReview:
        suggestions = extract_suggestions(sentences)
        return ProviderReview(
            summary=summarize_sentences(sentences, suggestions),
            suggestions=suggestions,
        )
