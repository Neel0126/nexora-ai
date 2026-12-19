"""Preview orchestration, provenance and stable suggestion identity.

An external provider (Gemini) runs only when the request carries the user's consent.
If it is not allowed, times out, fails or returns anything that does not validate,
the local rules produce the review and ``fallback_reason`` says why.
"""

from datetime import datetime
from hashlib import sha256
from zoneinfo import ZoneInfo

from app.ai.providers.base import AIProvider
from app.ai.providers.local import LocalProvider
from app.schemas.email import Candidate, EmailSource, FallbackReason, ProviderReview, Review, Suggestion
from app.utils.dates import DEFAULT_TIME_ZONE, resolve_deadline
from app.utils.email_text import prepare_body
from app.utils.text import split_unquoted_sentences


class ReviewUnavailable(Exception):
    """A provider failed, returned an ungrounded result or lacks permission."""


class UnverifiedSource(ValueError):
    """A candidate quoted text that is not in the email, or a deadline not in its quote."""


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def _normalized(text: str) -> str:
    return " ".join(text.split()).casefold()


def validate_provider_output(raw: object, sentences: list[str]) -> ProviderReview:
    """Pydantic validation plus grounding. Raises on the first unsupported candidate."""
    if isinstance(raw, ProviderReview):
        raw = raw.model_dump()
    result = ProviderReview.model_validate(raw)
    allowed = set(sentences)
    for candidate in result.suggestions:
        if not is_grounded(candidate, allowed):
            raise UnverifiedSource()
    return result


def is_grounded(candidate: Candidate, allowed: set[str]) -> bool:
    deadline = _normalized(candidate.deadline_text or "")
    return candidate.source_sentence in allowed and deadline in _normalized(candidate.source_sentence)


class EmailReviewService:
    def __init__(self, provider: AIProvider | None = None, fallback: AIProvider | None = None) -> None:
        self.provider = provider or LocalProvider()
        self.fallback = fallback or LocalProvider()

    def review(
        self,
        body: str,
        source_type: EmailSource = "paste",
        source_message_id: str | None = None,
        external_consent: bool = False,
        received_at: str | None = None,
        time_zone: str | None = None,
    ) -> Review:
        # Pasted HTML is read as text. The identity below still uses what was pasted, so it stays stable.
        sentences = split_unquoted_sentences(prepare_body(body))
        self._arrived = datetime.fromisoformat(received_at) if received_at else None
        self._zone = ZoneInfo(time_zone or DEFAULT_TIME_ZONE)
        message_id = source_message_id or _digest(body.strip().replace("\r\n", "\n"))
        provider, reason = self.provider, None
        if provider.external and not external_consent:
            # Never send content to an external model without the user's agreement.
            provider, reason = self.fallback, "consent_required"
        try:
            return self._run(provider, sentences, source_type, message_id, reason)
        except Exception:
            if not provider.external:
                raise ReviewUnavailable() from None
        try:
            return self._run(self.fallback, sentences, source_type, message_id, "provider_failed")
        except Exception:
            raise ReviewUnavailable() from None

    def _run(
        self, provider: AIProvider, sentences: list[str], source_type: EmailSource,
        message_id: str, reason: FallbackReason | None,
    ) -> Review:
        result = validate_provider_output(provider.review(sentences.copy()), sentences)
        suggestions = []
        seen = set()
        for candidate in result.suggestions:
            source = candidate.source_sentence
            deadline = _normalized(candidate.deadline_text or "")
            # Deduplicate equivalent instructions within this message only.
            key = (_normalized(candidate.title), deadline)
            if candidate.title.endswith("…"):
                # Long actions may share a display prefix but differ beyond the cutoff.
                key += (_normalized(source),)
            if key in seen:
                continue
            seen.add(key)
            resolved = resolve_deadline(candidate.deadline_text, self._arrived, self._zone)
            suggestions.append(Suggestion(
                **candidate.model_dump(),
                due_date=resolved.isoformat() if resolved else None,
                source_type=source_type,
                source_message_id=message_id,
                suggestion_id=_digest(repr((source_type, message_id, source, key))),
            ))
        return Review(summary=result.summary, suggestions=suggestions, method=provider.name,
                      fallback_reason=reason)
