from datetime import date
import unittest

from pydantic import ValidationError

from app.repositories.task_repository import InMemoryTaskRepository
from app.schemas.email import EXAMPLE, Email
from app.schemas.task import TaskCreate
from app.services.briefing_service import BriefingService
from app.services.email_service import EmailReviewService
from app.services.task_service import TaskService


class ServiceLayerTests(unittest.TestCase):
    def test_email_review_rules(self):
        service = EmailReviewService()
        result = service.review(EXAMPLE)
        self.assertIn("Friday", result.summary)
        self.assertEqual(
            [s.deadline_text for s in result.suggestions],
            ["by Thursday", "today"],
        )
        for s in result.suggestions:
            self.assertIn(s.source_sentence, EXAMPLE)

    def test_no_request_and_no_invented_date(self):
        service = EmailReviewService()
        self.assertEqual(service.review("The review is on Friday.").suggestions, [])
        res = service.review("Please share the slides.")
        self.assertIsNone(res.suggestions[0].deadline_text)

    def test_quotes_negation_and_duplicate(self):
        service = EmailReviewService()
        body = "Please do not reply.\nOn Friday Alex wrote:\nPlease send it."
        self.assertEqual(service.review(body).suggestions, [])
        self.assertEqual(len(service.review("Reply today. Reply today.").suggestions), 1)

    def test_email_schema_bounds(self):
        for invalid in ["  ", "x" * 20001]:
            with self.assertRaises(ValidationError):
                Email(body=invalid)

    def test_task_deduplication_and_briefing(self):
        repo = InMemoryTaskRepository()
        tasks = TaskService(repo)
        briefings = BriefingService(tasks)

        first = tasks.create_task(
            TaskCreate(
                title="Send the slides",
                source_sentence="Please send the slides by Thursday.",
                deadline_text="by Thursday",
            ),
            user_id="alice",
        )
        second = tasks.create_task(
            TaskCreate(
                title="Send the slides",
                source_sentence="Please send the slides by Thursday.",
                deadline_text="by Thursday",
            ),
            user_id="alice",
        )
        self.assertEqual(first.id, second.id)

        briefing = briefings.build_briefing(local_date=date(2026, 12, 16), user_id="alice")
        self.assertEqual(len(briefing.tasks), 1)
