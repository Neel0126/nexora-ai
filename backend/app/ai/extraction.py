"""Small, deterministic English request rules. Only explicit action clauses become tasks."""

import re

from app.schemas.email import MAX_SUGGESTIONS, Candidate

_VERBS = (
    "submit|send|confirm|review|prepare|complete|upload|reply|share|schedule|update|"
    "forward|check|book|finish|sign|draft|attach|follow up|bring|create|read|write|"
    "provide|return|join|attend|fill out|reschedule|pay|call|email|approve|revise|"
    "finalize|let me know|register|present|respond|print|collect|arrange"
)
_ACTION = re.compile(rf"^(?:{_VERBS})\b", re.I)
_POLITE = re.compile(
    r"^(?:(?:can|could|would|will) you |remember to |you (?:must|need to) )?"
    r"(?:(?:also|just|quickly|still)[, ]+)?(?:(?:please|kindly)[, ]+)?(?:(?:also|just|quickly|still)[, ]+)?", re.I
)
_SEPARATOR = re.compile(
    rf"(?:[,;]\s*|\s+(?:and|then)\s+)(?:and |then )?"
    rf"(?=(?:{_VERBS}|please|kindly|(?:can|could|would) you|do not|don['’]t)\b)", re.I
)
_SKIP = re.compile(
    r"^(?:no need|do not|don['’]t|never|ignore|disregard|note\b|be aware|see below|"
    r"have \w+ (?:send|review|prepare)|unsubscribe|click here|use code|enjoy\b|"
    r"find attached|see attached|feel free|shop now|buy now|use promo|take advantage|"
    r"update:|email (?:sent|received)|review (?:is|was)|join (?:our|us for) (?:newsletter|sale))"
    r"|\b(?:cancell?ed|no longer needed|no action required)\b",
    re.I,
)
_CANCEL = re.compile(
    r"^(?:(?:please )?(?:ignore|disregard|cancel) (?:my |the )?(?:last|previous|earlier) "
    r"(?:request|instruction|email|message)\b|(?:this|that|the previous) (?:request|task) "
    r"(?:is |was |has been )?(?:cancell?ed|withdrawn|no longer needed)\b)", re.I
)
_WEEKDAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"
_MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
_DATE = (
    rf"(?:today|tomorrow|(?:next |this )?{_WEEKDAY}(?:, \d{{1,2}} {_MONTH} \d{{4}})?|\d{{4}}-\d{{2}}-\d{{2}}|"
    rf"\d{{1,2}}(?:st|nd|rd|th)? {_MONTH}(?: \d{{4}})?|{_MONTH} \d{{1,2}}(?:,? \d{{4}})?)"
)
_TIME = r"(?:(?:1[0-2]|0?[1-9])(?::[0-5]\d)?\s?[ap]m|(?:[01]?\d|2[0-3]):[0-5]\d|noon|midnight)"
_ZONE = r"(?: (?:UTC|GMT|IST|PST|PDT|EST|EDT|CET|CEST))?"
_DEADLINE = re.compile(
    rf"\b(?:by |before |due |until )?(?:{_DATE}(?:,? (?:at )?{_TIME}{_ZONE})?|{_TIME}{_ZONE})\b",
    re.I,
)
_AMBIGUOUS = re.compile(r"\b(?:maybe|possibly|tentatively|around|or|sometime)\b", re.I)


def _extract_clause(clause: str, source: str, interview: bool) -> Candidate | None:
    clause = clause.strip(" .,;!?")
    action = _POLITE.sub("", clause).strip()
    if not action or _SKIP.search(action) or action.casefold().startswith(("not ", "cancel the request")):
        return None
    if not _ACTION.match(action) and action == clause:
        return None
    matches = list(_DEADLINE.finditer(action))
    deadline = None
    if len(matches) == 1 and not _AMBIGUOUS.search(action):
        match = matches[0]
        # A bare date inside a noun phrase ("Friday meeting") is not a due date.
        if match.end() == len(action) or match.group().lower().startswith(("by ", "before ", "due ", "until ")):
            deadline = match.group()
            if match.end() == len(action):
                action = re.sub(r"\s+(?:for|on|at)$", "", action[:match.start()].rstrip(" ,"), flags=re.I)
    if not action:
        return None
    if interview and action.casefold() == "confirm":
        action = "Confirm interview availability"
    title = action[0].upper() + action[1:]
    return Candidate(
        title=title if len(title) <= 300 else title[:299] + "…",
        source_sentence=source,
        deadline_text=deadline,
    )


def extract_suggestions(sentences: list[str]) -> list[Candidate]:
    result: list[Candidate] = []
    interview = False
    for source in sentences:
        text = " ".join(source.split())
        text = re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", text)
        text = re.sub(r"^(?:hello|hi|dear|hey)(?: [\w -]+)?,\s*", "", text, flags=re.I)
        text = re.sub(r"^(?:also|additionally|and|then|next|finally|lastly|one more thing)[, ]+", "", text, flags=re.I)
        if _CANCEL.match(text):
            if result:
                result.pop()
            continue
        clauses = _SEPARATOR.split(text)
        # Never turn "Alex will review and send ..." or a negated lead into a request.
        first = _extract_clause(clauses[0], source, interview)
        if not first:
            interview = bool(re.search(r"\binterview\b", text, re.I))
            continue
        result.append(first)
        for clause in clauses[1:]:
            if len(result) >= MAX_SUGGESTIONS:
                return result
            candidate = _extract_clause(clause, source, interview)
            if candidate:
                result.append(candidate)
        if len(result) >= MAX_SUGGESTIONS:
            return result
        interview = False
    return result
