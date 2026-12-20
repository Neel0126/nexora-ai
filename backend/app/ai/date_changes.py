"""Tell a definite change of date from a question about one.

"The review has moved to Thursday" is a definite change. "Could we do Thursday?" is a question, so the date
already confirmed stays as it is. A definite change is matched to one saved task by shared words, and
only a clear match is offered. Ties and weak matches offer nothing. Nothing here changes a task.
"""

import re
from datetime import datetime
from hashlib import sha256
from zoneinfo import ZoneInfo

from app.ai.extraction import _DATE, _TIME, _ZONE
from app.schemas.email import DateChange
from app.schemas.task import TaskRead
from app.utils.dates import resolve_deadline

_NEW_DATE = re.compile(rf"\b(?:{_DATE})(?:,? (?:at )?{_TIME}{_ZONE})?\b", re.I)
_CUE = re.compile(
    r"\b(?:moved|moves|moving|pushed|postponed|rescheduled|brought forward|extended|changed|updated|delayed|"
    r"now (?:due|on|at|scheduled|set)|new (?:deadline|date)|instead|no longer|deadline (?:is|has|was|will)|"
    r"is (?:now )?(?:due|on))\b", re.I)
_HEDGE = re.compile(
    r"\b(?:maybe|perhaps|possibly|might|tentatively|how about|what about|would .{0,30} work|does .{0,30} work|"
    r"could we|can we|should we|shall we|if possible|if that works|or)\b|\?\s*$", re.I)
_STOP = {"deadline", "moved", "moving", "pushed", "changed", "updated", "instead", "please", "could", "would",
         "with", "that", "this", "have", "been", "will", "from", "into", "date", "when", "also", "the", "and",
         "now", "new", "due", "you", "your", "for", "has", "was", "are", "not", "but", "task", "email"}


def _words(text: str | None) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", (text or "").lower()) if w not in _STOP}


def is_definite_change(sentence: str) -> bool:
    """A change cue and a date, with no question or hedge around it."""
    return bool(_NEW_DATE.search(sentence) and _CUE.search(sentence) and not _HEDGE.search(sentence))


def find_date_changes(
    sentences: list[str], tasks: list[TaskRead], arrived: datetime | None, zone: ZoneInfo,
) -> list[DateChange]:
    """At most one proposal per sentence, and only for open tasks that already have a date."""
    dated = [t for t in tasks if not t.completed and (t.due_date or t.deadline_text)]
    found: list[DateChange] = []
    for sentence in sentences:
        text = " ".join(sentence.split())
        if not dated or not is_definite_change(text):
            continue
        phrase_match = _NEW_DATE.search(text)
        assert phrase_match is not None
        phrase = phrase_match.group().strip()
        mine = _words(re.sub(_NEW_DATE, " ", text))
        scored = sorted(((len(mine & (_words(t.title) | _words(t.source_sentence))), t) for t in dated),
                        key=lambda pair: -pair[0])
        if not scored or scored[0][0] == 0 or (len(scored) > 1 and scored[1][0] == scored[0][0]):
            continue  # no clear task, so nothing is offered
        task = scored[0][1]
        resolved = resolve_deadline(phrase, arrived, zone)
        due = resolved.isoformat() if resolved else None
        if due and due == task.due_date:
            continue
        if not due and phrase.lower() == (task.deadline_text or "").lower().removeprefix("by ").strip():
            continue
        found.append(DateChange(
            suggestion_id=sha256(repr((task.id, text, phrase)).encode()).hexdigest()[:40],
            task_id=task.id, task_title=task.title, current_deadline_text=task.deadline_text,
            current_due_date=task.due_date, task_source_sentence=task.source_sentence,
            proposed_deadline_text=phrase, proposed_due_date=due, source_sentence=sentence,
        ))
    return found
