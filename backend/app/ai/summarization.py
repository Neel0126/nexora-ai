"""Rule-based and AI-assisted email summarization."""

from app.schemas.email import Suggestion


def summarize_sentences(
    sentences: list[str],
    suggestions: list[Suggestion],
    max_length: int = 400,
) -> str:
    """Build a concise summary from leading content and top extracted requests."""
    highlights = sentences[:1] + [item.source_sentence for item in suggestions[:2]]
    if not suggestions:
        highlights = sentences[:2]
    summary = " ".join(dict.fromkeys(highlights))
    if len(summary) > max_length:
        return summary[: max_length - 1] + "…"
    return summary
