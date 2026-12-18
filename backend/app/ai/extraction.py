"""Action-item and deadline extraction from email sentences."""

import re

from app.schemas.email import Suggestion

REQUEST_PATTERN = re.compile(
    r"^(?:please |kindly |(?:can|could|would) you |remember to |"
    r"(?:submit|send|confirm|review|prepare|complete|upload|reply|share|"
    r"schedule|update|forward|check|book|finish|sign|draft|attach|follow up)\b)",
    re.I,
)
NEGATION_PATTERN = re.compile(
    r"\b(?:do not|don['’]t|no need to|ignore|disregard|cancell?ed)\b",
    re.I,
)
DEADLINE_PATTERN = re.compile(
    r"\b(?:by |before |due )?(?:today|tomorrow|(?:next )?"
    r"(?:mon|tues|wednes|thurs|fri|satur|sun)day|\d{4}-\d{2}-\d{2})\b",
    re.I,
)
_PREFIX = re.compile(
    r"^(?:(?:can|could|would) you |remember to )?(?:please |kindly )?", re.I
)
_LIST_MARKER = re.compile(r"^(?:[-*•]|\d+[.)])\s+")


def _title(request: str, deadline: re.Match[str] | None) -> str:
    """Remove polite openings and trailing due dates, preserving the original separately."""
    text = request.rstrip(".!?")
    if deadline and deadline.end() == len(text):
        text = re.sub(r"\s+(?:for|on)$", "", text[:deadline.start()].rstrip(" ,"), flags=re.I)
    text = _PREFIX.sub("", text).strip() or request
    text = text[0].upper() + text[1:]
    return text if len(text) <= 300 else text[:299] + "…"


def extract_suggestions(sentences: list[str]) -> list[Suggestion]:
    """Extract candidate action items and optional deadline phrases using local rules."""
    suggestions: list[Suggestion] = []
    for sentence in sentences:
        request = _LIST_MARKER.sub("", sentence)
        if not REQUEST_PATTERN.match(request) or NEGATION_PATTERN.search(request):
            continue
        if re.match(r"^(?:please |kindly )?(?:note that|be aware that|see below\b)", request, re.I):
            continue
        date_match = DEADLINE_PATTERN.search(request)
        suggestions.append(
            Suggestion(
                title=_title(request, date_match),
                source_sentence=sentence,
                deadline_text=date_match.group() if date_match else None,
            )
        )
    return suggestions
