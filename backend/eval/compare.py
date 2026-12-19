"""Compare review methods on the labelled synthetic emails.

    python -m eval.compare                       # local rules on the 20 dev emails
    python -m eval.compare --gemini --consent    # also Gemini (needs GEMINI_API_KEY)
    python -m eval.compare --split holdout --final   # Week 8 only, run once

Only synthetic emails are ever sent to Gemini. ``--consent`` records that you agree to that.
A suggestion is correct when its source sentence contains the labelled snippet and its
title contains the labelled keyword. A matched suggestion with the wrong deadline counts as
a deadline mistake, separately from missed and false suggestions.
"""

import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path
import time

from app.ai.providers.gemini import GeminiProvider
from app.ai.providers.local import LocalProvider
from app.core.config import Settings
from app.services.email_service import EmailReviewService

DATA = Path(__file__).with_name("labelled_emails.json")
# Written by the one allowed holdout run. While it exists, the holdout split refuses to run again.
HOLDOUT_RESULT = Path(__file__).with_name("holdout_result.json")


def _n(text: str | None) -> str:
    return " ".join((text or "").split()).casefold()


@dataclass
class Result:
    method: str
    emails: int = 0
    labelled: int = 0
    suggested: int = 0
    correct: int = 0
    deadline_wrong: int = 0
    missed: int = 0
    false: int = 0
    fallbacks: int = 0
    examples: list[str] = field(default_factory=list)

    @property
    def precision(self) -> float:
        return (self.correct + self.deadline_wrong) / self.suggested if self.suggested else 1.0

    @property
    def recall(self) -> float:
        return (self.correct + self.deadline_wrong) / self.labelled if self.labelled else 1.0


def score_case(suggestions: list[dict], expected: list[dict]) -> dict:
    """Greedy one-to-one matching. Returns counts and readable mistake descriptions."""
    unused = list(expected)
    correct = wrong = false = 0
    notes: list[str] = []
    for s in suggestions:
        hit = next((e for e in unused if _n(e["source"]) in _n(s["source_sentence"])
                    and _n(e["title_has"]) in _n(s["title"])), None)
        if hit is None:
            false += 1
            notes.append(f"false: {s['title']!r}")
            continue
        unused.remove(hit)
        if _n(hit["deadline"]) == _n(s["deadline_text"]):
            correct += 1
        else:
            wrong += 1
            notes.append(f"deadline: {s['title']!r} got {s['deadline_text']!r}, expected {hit['deadline'] or None!r}")
    notes += [f"missed: {e['title_has']!r}" for e in unused]
    return {"correct": correct, "deadline_wrong": wrong, "false": false, "missed": len(unused), "notes": notes}


def evaluate(method: str, service: EmailReviewService, cases: list[dict], consent: bool, pause: float = 0) -> Result:
    result = Result(method)
    for index, case in enumerate(cases):
        if pause and index:
            time.sleep(pause)  # eases Gemini rate limits; never changes a score
        review = service.review(case["body"], external_consent=consent)
        counts = score_case([s.model_dump() for s in review.suggestions], case["expected"])
        result.emails += 1
        result.labelled += len(case["expected"])
        result.suggested += len(review.suggestions)
        result.fallbacks += review.fallback_reason is not None
        for key in ("correct", "deadline_wrong", "false", "missed"):
            setattr(result, key, getattr(result, key) + counts[key])
        result.examples += [f"{case['id']} {case['label']}: {note}" for note in counts["notes"]]
    return result


def load_cases(split: str) -> list[dict]:
    return [c for c in json.loads(DATA.read_text(encoding="utf-8"))["cases"] if c["split"] == split]


def table(results: list[Result]) -> str:
    head = f"{'method':<12}{'emails':>7}{'labelled':>9}{'correct':>8}{'dl wrong':>9}{'missed':>7}{'false':>6}{'fallbacks':>10}{'prec':>7}{'recall':>8}"
    rows = [head, "-" * len(head)]
    for r in results:
        rows.append(f"{r.method:<12}{r.emails:>7}{r.labelled:>9}{r.correct:>8}{r.deadline_wrong:>9}"
                    f"{r.missed:>7}{r.false:>6}{r.fallbacks:>10}{r.precision:>7.2f}{r.recall:>8.2f}")
    return "\n".join(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=["dev", "holdout"], default="dev")
    parser.add_argument("--gemini", action="store_true")
    parser.add_argument("--consent", action="store_true", help="agree to send these synthetic emails to Gemini")
    parser.add_argument("--final", action="store_true", help="required for the holdout split")
    parser.add_argument("--json", type=Path, help="also write results to this file")
    parser.add_argument("--pause", type=float, default=0, help="seconds to wait between Gemini calls")
    args = parser.parse_args()
    if args.split == "holdout" and not args.final:
        raise SystemExit("The holdout split is reserved for the final run. Add --final to confirm.")
    if args.split == "holdout" and HOLDOUT_RESULT.exists():
        raise SystemExit(f"The holdout split was already run once ({HOLDOUT_RESULT.name}). It is not run again.")
    cases = load_cases(args.split)
    results = [evaluate("local-rules", EmailReviewService(LocalProvider()), cases, False)]
    if args.gemini:
        settings = Settings()
        if not settings.gemini_api_key or not args.consent:
            print("Skipping Gemini: set GEMINI_API_KEY and pass --consent (synthetic emails only).")
        else:
            provider = GeminiProvider(settings)
            results.append(evaluate("gemini", EmailReviewService(provider), cases, True, args.pause))
    print(f"Split: {args.split} ({len(cases)} emails)\n")
    print(table(results))
    for r in results:
        print(f"\n{r.method} mistakes ({len(r.examples)}):")
        print("\n".join("  " + e for e in r.examples) or "  none")
    payload = json.dumps([r.__dict__ for r in results], indent=1)
    if args.split == "holdout":
        HOLDOUT_RESULT.write_text(payload, encoding="utf-8")
        print(f"\nSaved {HOLDOUT_RESULT.name}. The holdout split will not run again.")
    if args.json:
        args.json.write_text(payload, encoding="utf-8")


if __name__ == "__main__":
    main()
