"""Break a task into a few ordered steps with a rough effort and what each step waits for.

Plain templates chosen by the task's opening verb. Nothing leaves the server. The person picks the steps
they want. Effort is a rough guide in minutes, not a promise.
"""

import re

from app.schemas.insights import MAX_SUBTASKS, Subtask

# (verbs, steps). A step is (title with {what}, effort, depends_on as 1-based step numbers).
_TEMPLATES: list[tuple[str, list[tuple[str, int, tuple[int, ...]]]]] = [
    ("send|submit|forward|share|upload|return|attach|deliver", [
        ("Gather what is needed for {what}", 15, ()),
        ("Prepare {what}", 30, (1,)),
        ("Check it against the request", 10, (2,)),
        ("Send {what}", 5, (3,)),
    ]),
    ("prepare|draft|write|create|finalize|finalise|revise|present|complete|finish|fill out", [
        ("List what {what} must cover", 15, ()),
        ("Make a first version of {what}", 45, (1,)),
        ("Review and revise {what}", 20, (2,)),
        ("Finish {what}", 10, (3,)),
    ]),
    ("schedule|book|arrange|reschedule|register", [
        ("Check your availability for {what}", 10, ()),
        ("Propose or book a time for {what}", 10, (1,)),
        ("Confirm it and add it to your calendar", 5, (2,)),
    ]),
    ("review|read|check|approve|sign|proofread", [
        ("Read through {what}", 30, ()),
        ("Note anything to change", 15, (1,)),
        ("Reply with your decision", 10, (2,)),
    ]),
    ("pay", [
        ("Find the invoice or amount for {what}", 5, ()),
        ("Check the amount is right", 5, (1,)),
        ("Pay {what}", 10, (2,)),
        ("Keep the receipt", 5, (3,)),
    ]),
    ("confirm|reply|respond|call|email|let me know|follow up", [
        ("Check what you need before you reply", 10, ()),
        ("Write your reply", 10, (1,)),
        ("Send it", 5, (2,)),
    ]),
]
_DEFAULT = [
    ("Be clear what {what} needs", 10, ()),
    ("Do the main work for {what}", 30, (1,)),
    ("Check it and finish", 10, (2,)),
]


def _what(title: str, verbs: str | None) -> str:
    rest = re.sub(rf"^(?:{verbs})\b\s*", "", title.strip(), flags=re.I) if verbs else title.strip()
    rest = rest.strip(" .") or title.strip()
    return rest[:80]


def suggest_subtasks(title: str) -> list[Subtask]:
    """Ordered steps. Step ids are s1, s2, … so the same title always gives the same ids."""
    chosen, verbs = _DEFAULT, None
    for pattern, steps in _TEMPLATES:
        if re.match(rf"^(?:{pattern})\b", title.strip(), re.I):
            chosen, verbs = steps, pattern
            break
    what = _what(title, verbs)
    result: list[Subtask] = []
    for number, (text, effort, deps) in enumerate(chosen[:MAX_SUBTASKS], start=1):
        result.append(Subtask(id=f"s{number}", title=text.format(what=what)[:200], effort_minutes=effort,
                              depends_on=[f"s{d}" for d in deps]))
    return result


def keep_selected(steps: list[Subtask], selected: list[str]) -> list[Subtask]:
    """Only the chosen steps, in their original order. A dependency on a step that was not chosen is
    replaced by what that step itself waited for, so the order the person sees still makes sense."""
    chosen = set(selected)
    by_id = {s.id: s for s in steps}

    def kept(dep_ids: list[str]) -> list[str]:
        out: list[str] = []
        for dep in dep_ids:
            if dep in chosen:
                out.append(dep)
            else:
                out += kept(by_id[dep].depends_on)
        return list(dict.fromkeys(out))

    return [s.model_copy(update={"depends_on": kept(s.depends_on)}) for s in steps if s.id in chosen]
