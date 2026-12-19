import unittest

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

WORK = ("Hi Neel,\n\nThanks for joining the call yesterday. The client liked the prototype but wants a few changes. "
        "Please send the updated wireframes by Friday 5pm. Also can you share the revised budget with Priya? "
        "I will book the meeting room.\n\nRegards,\nSam")


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(Settings(environment="development", auth_mode_setting="local")))

    def review(self, body):
        return self.client.post("/api/v1/emails/review", json={"body": body}).json()

    def test_summary_says_what_the_email_is_about_then_what_it_asks(self):
        r = self.review(WORK)
        self.assertTrue(r["summary"].startswith("The client liked the prototype"))
        self.assertIn("Send the updated wireframes (by Friday 5pm)", r["summary"])
        self.assertNotIn("Thanks for joining", r["summary"])

    def test_also_can_you_is_a_request(self):
        titles = [s["title"] for s in self.review(WORK)["suggestions"]]
        self.assertEqual(titles, ["Send the updated wireframes", "Share the revised budget with Priya"])

    def test_greeting_is_not_the_summary_and_no_request_is_said_plainly(self):
        r = self.review("Dear customer, your statement for November is now available. Do not share your OTP with anyone.")
        self.assertEqual(r["suggestions"], [])
        self.assertTrue(r["summary"].startswith("Your statement for November is now available."))
        self.assertTrue(r["summary"].endswith("No request for you in this email."))

    def test_summary_stays_within_the_limit(self):
        r = self.review("Please " + "send the report " * 3 + "today. " + "Update on the project status is long. " * 30)
        self.assertLessEqual(len(r["summary"]), 400)


if __name__ == "__main__":
    unittest.main()
