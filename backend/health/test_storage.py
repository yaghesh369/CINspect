from datetime import timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.db import OperationalError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from health.models import Feedback, ShareReport


VALID_CIN = "U12345DL2024PLC123456"


class ShareEndpointTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.create_url = reverse("create-share")

    def create_share(self, text=VALID_CIN):
        return self.client.post(self.create_url, {"text": text}, format="json")

    def test_create_and_read_share_redecodes_text_and_expires_in_30_days(self):
        response = self.create_share(VALID_CIN + "\nABC-1234")

        self.assertEqual(response.status_code, 201)
        report = ShareReport.objects.get(pk=response.json()["id"])
        self.assertEqual(report.text, VALID_CIN + "\nABC-1234")
        self.assertEqual(response.json()["line_count"], 2)
        self.assertAlmostEqual(
            (report.expires_at - report.created_at).total_seconds(),
            timedelta(days=30).total_seconds(),
            delta=1,
        )

        read_response = self.client.get(
            reverse("read-share", args=[report.id])
        )

        self.assertEqual(read_response.status_code, 200)
        self.assertEqual(
            [result["normalized"] for result in read_response.json()["results"]],
            [VALID_CIN, "ABC-1234"],
        )
        self.assertIn("expires_at", read_response.json())

    def test_expired_and_unknown_share_links_return_the_same_404(self):
        report = ShareReport.objects.create(
            text=VALID_CIN,
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        expired = self.client.get(reverse("read-share", args=[report.id]))
        unknown = self.client.get(
            reverse("read-share", args=["8c2c487a-d403-477a-a3e8-976cf28b081e"])
        )

        self.assertEqual(expired.status_code, 404)
        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(expired.json(), unknown.json())

    def test_global_report_rate_limit_returns_429(self):
        now = timezone.now()
        ShareReport.objects.bulk_create(
            [
                ShareReport(
                    text=VALID_CIN,
                    created_at=now - timedelta(minutes=10),
                    expires_at=now + timedelta(days=1),
                )
                for _ in range(20)
            ]
        )

        response = self.create_share()

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["code"], "RATE_LIMITED")

    def test_report_capacity_returns_storage_full(self):
        now = timezone.now()
        ShareReport.objects.bulk_create(
            [
                ShareReport(text=VALID_CIN, expires_at=now + timedelta(days=1))
                for _ in range(200)
            ]
        )

        response = self.create_share()

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "STORAGE_FULL")

    def test_creation_deletes_expired_reports_and_90_day_feedback(self):
        now = timezone.now()
        expired = ShareReport.objects.create(
            text=VALID_CIN,
            expires_at=now - timedelta(seconds=1),
        )
        old_feedback = Feedback.objects.create(
            identifier=VALID_CIN,
            message="Old feedback",
            created_at=now - timedelta(days=91),
        )

        response = self.create_share()

        self.assertEqual(response.status_code, 201)
        self.assertFalse(ShareReport.objects.filter(pk=expired.pk).exists())
        self.assertFalse(Feedback.objects.filter(pk=old_feedback.pk).exists())

    def test_database_failure_returns_storage_unavailable(self):
        with patch("health.views._acquire_write_lock", side_effect=OperationalError):
            response = self.create_share()

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "STORAGE_UNAVAILABLE")


class FeedbackEndpointTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = reverse("create-feedback")

    def submit(self, identifier=VALID_CIN, message="The result looks wrong"):
        return self.client.post(
            self.url,
            {"identifier": identifier, "message": message},
            format="json",
        )

    def test_feedback_stores_only_submitted_identifier_and_message(self):
        response = self.submit(identifier="")

        self.assertEqual(response.status_code, 201)
        saved = Feedback.objects.get()
        self.assertEqual(saved.identifier, "")
        self.assertEqual(saved.message, "The result looks wrong")

    def test_feedback_message_is_limited_to_1000_characters(self):
        response = self.submit(message="x" * 1001)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "MESSAGE_TOO_LONG")
        self.assertEqual(Feedback.objects.count(), 0)

    def test_global_feedback_rate_limit_returns_429(self):
        now = timezone.now()
        Feedback.objects.bulk_create(
            [
                Feedback(
                    identifier=VALID_CIN,
                    message="Earlier feedback",
                    created_at=now - timedelta(minutes=10),
                )
                for _ in range(50)
            ]
        )

        response = self.submit()

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["code"], "RATE_LIMITED")

    def test_feedback_creation_deletes_expired_reports_and_old_feedback(self):
        now = timezone.now()
        expired = ShareReport.objects.create(
            text=VALID_CIN,
            expires_at=now - timedelta(seconds=1),
        )
        old_feedback = Feedback.objects.create(
            identifier=VALID_CIN,
            message="Old feedback",
            created_at=now - timedelta(days=91),
        )

        response = self.submit()

        self.assertEqual(response.status_code, 201)
        self.assertFalse(ShareReport.objects.filter(pk=expired.pk).exists())
        self.assertFalse(Feedback.objects.filter(pk=old_feedback.pk).exists())

    def test_database_failure_returns_storage_unavailable(self):
        with patch("health.views._acquire_write_lock", side_effect=OperationalError):
            response = self.submit()

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "STORAGE_UNAVAILABLE")


class CleanupCommandTests(TestCase):
    def test_cleanup_deletes_expired_data_but_keeps_live_rows(self):
        now = timezone.now()
        expired_report = ShareReport.objects.create(
            text=VALID_CIN,
            expires_at=now - timedelta(seconds=1),
        )
        active_report = ShareReport.objects.create(
            text=VALID_CIN,
            expires_at=now + timedelta(days=1),
        )
        old_feedback = Feedback.objects.create(
            identifier=VALID_CIN,
            message="Old feedback",
            created_at=now - timedelta(days=91),
        )
        recent_feedback = Feedback.objects.create(
            identifier=VALID_CIN,
            message="Recent feedback",
        )

        call_command("cleanup_expired", stdout=None)

        self.assertFalse(ShareReport.objects.filter(pk=expired_report.pk).exists())
        self.assertTrue(ShareReport.objects.filter(pk=active_report.pk).exists())
        self.assertFalse(Feedback.objects.filter(pk=old_feedback.pk).exists())
        self.assertTrue(Feedback.objects.filter(pk=recent_feedback.pk).exists())
