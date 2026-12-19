import json
import subprocess
import sys
import unittest
from pathlib import Path

from eval.compare import DATA, load_cases, score_case
from app.ai.providers.local import LocalProvider
from app.services.email_service import EmailReviewService

ROOT = Path(__file__).resolve().parents[1]
S = lambda title, src, dl: {"title": title, "source_sentence": src, "deadline_text": dl}
E = lambda src, kw, dl: {"source": src, "title_has": kw, "deadline": dl}


class DatasetTests(unittest.TestCase):
    def test_thirty_emails_with_ten_reserved(self):
        cases = json.loads(DATA.read_text(encoding="utf-8"))["cases"]
        self.assertEqual(len(cases), 30)
        self.assertEqual(len(load_cases("holdout")), 10)
        self.assertEqual(len(load_cases("dev")), 20)
        self.assertEqual(len({c["id"] for c in cases}), 30)
        for case in cases:
            for label in case["expected"]:
                self.assertIn(label["source"].casefold(), " ".join(case["body"].split()).casefold(), case["id"])

    def test_regression_set_is_part_of_dev_split(self):
        regression = {c["body"] for c in json.loads((ROOT / "tests/emails.json").read_text(encoding="utf-8"))}
        self.assertTrue(regression <= {c["body"] for c in load_cases("dev")})


class ScoringTests(unittest.TestCase):
    def test_counts(self):
        expected = [E("send the slides", "slides", "by Thursday"), E("book room", "room", ""),
                    E("call Sam", "call", "")]
        got = [S("Send the slides", "Please send the slides.", None),   # right action, wrong deadline
               S("Book the room", "Please book room now.", None),        # correct
               S("Wire money", "Wire money today.", "today")]            # false
        r = score_case(got, expected)
        self.assertEqual((r["correct"], r["deadline_wrong"], r["false"], r["missed"]), (1, 1, 1, 1))
        self.assertEqual(len(r["notes"]), 3)

    def test_same_sentence_two_actions_match_one_to_one(self):
        src = "Prepare the slides by Monday and send the agenda by Tuesday."
        r = score_case([S("Prepare the slides", src, "by Monday"), S("Send the agenda", src, "by Tuesday")],
                       [E("slides", "slides", "by Monday"), E("agenda", "agenda", "by Tuesday")])
        self.assertEqual((r["correct"], r["false"], r["missed"]), (2, 0, 0))


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-W", "ignore", "-m", "eval.compare", *args],
                              cwd=ROOT, capture_output=True, text=True)

    def test_holdout_needs_final_flag(self):
        r = self.run_cli("--split", "holdout")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--final", r.stderr)

    def test_dev_run_and_gemini_skipped_without_key(self):
        r = self.run_cli("--gemini")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("local-rules", r.stdout)
        self.assertIn("Skipping Gemini", r.stdout)


if __name__ == "__main__":
    unittest.main()
