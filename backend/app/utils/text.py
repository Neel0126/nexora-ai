"""Text normalization helpers for email preprocessing."""

import re

_QUOTE_BOUNDARY = re.compile(
    r"(?im)^[ \t]*(?:>|On .+ wrote:|-- *$|-----Original Message-----)"
)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_GREETING_OR_SIGNOFF = re.compile(
    r"(?:hello|hi|dear)(?: [\w -]+)?[,!]?|(?:thanks|regards)[,!]?",
    re.I,
)


def split_unquoted_sentences(body: str) -> list[str]:
    """Strip common quoted replies/signatures and return unique non-greeting sentences."""
    current = _QUOTE_BOUNDARY.split(body, maxsplit=1)[0]
    sentences = [s.strip() for s in _SENTENCE_SPLIT.split(current) if s.strip()]
    content = [s for s in sentences if not _GREETING_OR_SIGNOFF.fullmatch(s)]
    return list(dict.fromkeys(content))
