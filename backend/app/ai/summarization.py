"""Rule-based email summary: what the email is about, then what it asks for."""

import re

from app.schemas.email import Candidate

# Greetings, thanks and sign-offs say nothing about the email's purpose.
_FILLER = re.compile(
    r"^(?:hi|hello|dear|hey|thanks?|thank you|regards|best|cheers|sincerely|warm regards|kind regards|"
    r"hope (?:you|this)|i hope|greetings|good (?:morning|afternoon|evening))\b|^congratulations!?$",
    re.I,
)
_LIMIT = 400


_SALUTATION = re.compile(r"^(?:hi|hello|dear|hey)\b[^,]{0,40},\s*", re.I)


def _clean(sentence: str) -> str:
    text = _SALUTATION.sub("", sentence.strip())
    return text[:1].upper() + text[1:]


def _substantive(sentence: str) -> bool:
    text = _clean(sentence)
    return len(text.split()) >= 4 and not _FILLER.match(text)


def _ask(item: Candidate) -> str:
    title = item.title.rstrip(".")
    return f"{title} ({item.deadline_text.strip()})" if item.deadline_text else title


def summarize_sentences(sentences: list[str], suggestions: list[Candidate], max_length: int = _LIMIT) -> str:
    """The first sentence that says what the email is about, then the requests found in it."""
    asked = {item.source_sentence for item in suggestions}
    gist = next((_clean(s) for s in sentences if _substantive(s) and s not in asked), None)
    if gist is None and not suggestions:
        gist = next((_clean(s) for s in sentences if s.strip()), "")
    parts = [gist] if gist else []
    if suggestions:
        shown = [_ask(item) for item in suggestions[:3]]
        more = len(suggestions) - len(shown)
        parts.append("Asks you to: " + "; ".join(shown) + (f"; and {more} more." if more else "."))
    else:
        parts.append("No request for you in this email.")
    summary = " ".join(parts)
    return summary if len(summary) <= max_length else summary[: max_length - 1].rstrip() + "…"
