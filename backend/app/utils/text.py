"""Keep verbatim spans, including wrapped lines, for the review UI."""

import re

_BOUNDARY = re.compile(
    r"(?im)^[ \t]*(?:>|on [^\n]+ wrote:|--[ \t]*\r?$|-{2,}[ \t]*(?:original message|forwarded message)"
    r"|begin forwarded message:|from:[ \t]+.+\n(?:sent|date|to):"
    r"|(?:best(?: regards)?|kind regards|regards|sincerely|thanks|thank you|cheers)[,!]?[ \t]*\r?$"
    r"|sent from my\b)"
)
_GREETING = re.compile(r"(?:hello|hi|dear|hey)(?: [\w -]+)?[,!]?", re.I)
_BREAK = re.compile(r"(?<=[.!?])\s+|\r?\n\s*")
_LIST = re.compile(r"(?:[-*•]|\d+[.)])\s+")
_CONTINUATION = re.compile(r"(?:,|\b(?:at|by|on|and|to|from|before|please))$", re.I)
_NEW_REQUEST = re.compile(
    r"(?:please|kindly|can you|could you|would you|send|share|submit|review|prepare|upload|confirm|reply)\b", re.I
)


def split_unquoted_sentences(body: str) -> list[str]:
    current = _BOUNDARY.split(body, maxsplit=1)[0].strip()
    parts: list[str] = []
    start = 0
    for gap in _BREAK.finditer(current):
        before = current[start:gap.start()].strip()
        if not before or re.fullmatch(r"\d{1,3}\.", before):
            continue  # numbered list marker
        if not before.endswith((".", "!", "?")) and gap.group().count("\n") == 1:
            if not _LIST.match(current, gap.end()) and not _GREETING.fullmatch(before):
                if _CONTINUATION.search(before) or (
                    current[gap.end()].islower() and not _NEW_REQUEST.match(current, gap.end())
                ):
                    continue
        parts.append(before)
        start = gap.end()
    parts.append(current[start:].strip())
    return list(dict.fromkeys(part for part in parts if part and not _GREETING.fullmatch(part)))
