import unittest

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.email_service import EmailReviewService
from app.utils.email_text import looks_like_html, prepare_body

NSE_STYLE = """<html><head><style>p{color:red}</style></head><body>
<p>Dear Investor,</p>
<p>Information as on {{last_date_of_saturday}} provided by {{tm_name}} is attached.</p>
<p>Please follow the procedure given below for opening the attachment:</p>
<ol><li>Click on the attachment provided with this mail.</li><li>The password is your PAN number in upper case.</li></ol>
<div><strong> Dos and Don&rsquo;ts for Retail Investors: </strong></div>
<ol><li>Please verify the bank account details of the broker before transferring funds.</li>
<li>Do not share your login ID, password, OTP, TPIN with any person.</li></ol>
<p>Visit <a href="https://investor.sebi.gov.in">https://investor.sebi.gov.in</a></p>
<script>Please wire the money today.</script>
</body></html>"""


class DetectionTests(unittest.TestCase):
    def test_html_is_recognised_and_plain_text_is_left_alone(self):
        self.assertTrue(looks_like_html(NSE_STYLE))
        self.assertTrue(looks_like_html("<!DOCTYPE html><p>Hi</p>"))
        self.assertTrue(looks_like_html("<p>Please send the form.</p><p>Thanks</p>"))
        for plain in ("Please send the form by Friday.", "Reply to Priya <priya@example.test> today.",
                      "If a < b and c > d, call me.", "I <3 this plan. Please confirm.", "Use the <name> field.",
                      "Please send <b>this copy now."):  # a single stray tag is not enough
            with self.subTest(plain=plain):
                self.assertFalse(looks_like_html(plain))
                self.assertEqual(prepare_body(plain), plain)

    def test_conversion_drops_markup_scripts_and_styles(self):
        text = prepare_body(NSE_STYLE)
        for leftover in ("<", ">", "color:red", "wire the money", "&rsquo;"):
            self.assertNotIn(leftover, text)
        self.assertIn("Please follow the procedure given below for opening the attachment:", text)
        self.assertIn("Don\u2019ts for Retail Investors", text)

    def test_an_empty_conversion_keeps_the_original(self):
        only_script = "<script>Please send money</script><style>p{}</style>"
        self.assertEqual(prepare_body(only_script), only_script)


class ReviewTests(unittest.TestCase):
    def test_pasted_html_gives_the_same_suggestions_as_the_text(self):
        service = EmailReviewService()
        html = service.review(NSE_STYLE, "paste")
        titles = [s.title for s in html.suggestions]
        self.assertGreaterEqual(len(titles), 2)
        self.assertTrue(any("bank account" in t.lower() for t in titles), titles)
        for s in html.suggestions:
            self.assertNotIn("<", s.source_sentence)
            self.assertNotIn(">", s.source_sentence)
            self.assertNotIn("wire the money", s.source_sentence.lower())
        text = service.review(prepare_body(NSE_STYLE), "paste")
        self.assertEqual(titles, [s.title for s in text.suggestions])

    def test_suggestion_identity_is_stable_for_the_same_paste(self):
        service = EmailReviewService()
        a = service.review(NSE_STYLE, "paste")
        b = service.review(NSE_STYLE, "paste")
        self.assertEqual([s.suggestion_id for s in a.suggestions], [s.suggestion_id for s in b.suggestions])

    def test_the_api_reads_pasted_html(self):
        client = TestClient(create_app(Settings(environment="development", auth_mode_setting="local")))
        r = client.post("/api/v1/emails/review", json={"body": "<p>Hi Sam,</p><p>Please send the signed form by Friday.</p>"})
        self.assertEqual(r.status_code, 200)
        items = r.json()["suggestions"]
        self.assertEqual([i["title"] for i in items], ["Send the signed form"])
        self.assertEqual(items[0]["deadline_text"], "by Friday")
        self.assertEqual(items[0]["source_sentence"], "Please send the signed form by Friday.")


if __name__ == "__main__":
    unittest.main()
