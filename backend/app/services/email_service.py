"""Preview orchestration, provenance and stable suggestion identity."""

from hashlib import sha256

from app.ai.providers.base import AIProvider
from app.ai.providers.local import LocalProvider
from app.schemas.email import EmailSource, ProviderReview, Review, Suggestion
from app.utils.text import split_unquoted_sentences


class ReviewUnavailable(Exception):
    """A provider failed, returned an ungrounded result or lacks permission."""


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def _normalized(text: str) -> str:
    return " ".join(text.split()).casefold()


class EmailReviewService:
    def __init__(self, provider: AIProvider | None = None) -> None:
        self.provider = provider or LocalProvider()

    def review(
        self, body: str, source_type: EmailSource = "paste", source_message_id: str | None = None
    ) -> Review:
        # No consent mechanism exists in Week 1. Even a configured external provider stays off.
        if self.provider.external:
            raise ReviewUnavailable()
        sentences = split_unquoted_sentences(body)
        allowed = set(sentences)
        message_id = source_message_id or _digest(body.strip().replace("\r\n", "\n"))
        try:
            raw = self.provider.review(sentences.copy())
            if isinstance(raw, ProviderReview):
                raw = raw.model_dump()
            result = ProviderReview.model_validate(raw)
            suggestions = []
            seen = set()
            for candidate in result.suggestions:
                source = candidate.source_sentence
                deadline = _normalized(candidate.deadline_text or "")
                if source not in allowed or deadline not in _normalized(source):
                    raise ValueError("Unverified source")
                # Deduplicate equivalent instructions within this message only.
                key = (_normalized(candidate.title), deadline)
                if candidate.title.endswith("…"):
                    # Long actions may share a display prefix but differ beyond the cutoff.
                    key += (_normalized(source),)
                if key in seen:
                    continue
                seen.add(key)
                suggestions.append(Suggestion(
                    **candidate.model_dump(),
                    source_type=source_type,
                    source_message_id=message_id,
                    suggestion_id=_digest(repr((source_type, message_id, source, key))),
                ))
            return Review(summary=result.summary, suggestions=suggestions, method=self.provider.name)
        except Exception:
            raise ReviewUnavailable() from None
