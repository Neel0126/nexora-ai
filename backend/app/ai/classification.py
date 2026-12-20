"""Local rules that label a task. Nothing leaves the server and the person can change every label.

Category is career, education, finance, work or promotions. When no group clearly wins the label is
"uncertain", which is also an option the person can pick. Urgency comes from the date and from words such as
"today" or "urgent". With neither it is "uncertain" too, never a guess.
"""

import re
from datetime import date

from app.schemas.email import Candidate
from app.schemas.insights import Category, Urgency

_WORDS: dict[str, re.Pattern[str]] = {
    "promotions": re.compile(
        r"\b(?:sale|discount|coupon|promo(?:tion|code)?|unsubscribe|newsletter|deal|deals|shop|voucher|"
        r"\d+\s?% off|limited time|free shipping|exclusive offer)\b", re.I),
    "finance": re.compile(
        r"\b(?:invoice|payment|pay|bill|budget|tax|taxes|bank|receipt|expense|expenses|reimburse\w*|refund|"
        r"salary|loan|rent|fee|fees|insurance|statement|transfer)\b|[$€£₹]\s?\d", re.I),
    "career": re.compile(
        r"\b(?:interview|recruiter|hiring|job|resume|cv|internship|career|candidate|offer letter|"
        r"referral|networking|linkedin)\b", re.I),
    "education": re.compile(
        r"\b(?:assignment|homework|exam|exams|class|lecture|course|professor|university|college|school|"
        r"syllabus|thesis|semester|grade|grades|quiz|campus|library|lab|tutorial)\b", re.I),
    "work": re.compile(
        r"\b(?:meeting|project|report|slides|client|team|manager|sprint|standup|presentation|proposal|"
        r"roadmap|ticket|release|deck|agenda|stakeholder|review)\b", re.I),
}
_TODAY = re.compile(r"\b(?:today|asap|urgent(?:ly)?|immediately|right away|end of day|eod|tonight)\b", re.I)


def classify_category(title: str | None, context: str | None = None) -> Category:
    """The best-matching group, or "uncertain" when nothing matches or two groups tie.

    Words in the title count double, because the sentence around it can be about something else."""
    scores = {name: 2 * len(pattern.findall(title or "")) + len(pattern.findall(context or ""))
              for name, pattern in _WORDS.items()}
    # Promotional wording wins on its own: a sale email that mentions payment is still a promotion.
    if scores["promotions"] >= 2:
        return "promotions"
    best = max(scores.values())
    if best == 0:
        return "uncertain"
    winners = [name for name, score in scores.items() if score == best]
    return winners[0] if len(winners) == 1 else "uncertain"  # type: ignore[return-value]


def classify_urgency(due_date: str | None, today: date, *texts: str | None) -> Urgency:
    """high: overdue, due today or tomorrow, or worded as urgent. medium: due within a week. low: later."""
    text = " ".join(t for t in texts if t)
    if due_date:
        try:
            days = (date.fromisoformat(due_date) - today).days
        except ValueError:
            return "uncertain"
        if days <= 1:
            return "high"
        return "medium" if days <= 7 else "low"
    return "high" if _TODAY.search(text) else "uncertain"


def classify_email(suggestions: list[Candidate]) -> str:
    """Classify an email as actionable or informational based on extracted items."""
    return "actionable" if suggestions else "informational"
