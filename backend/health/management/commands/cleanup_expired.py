from datetime import timedelta

from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, transaction
from django.utils import timezone

from health.models import Feedback, RateLimitLock, ShareReport


class Command(BaseCommand):
    help = "Delete expired shared reports and feedback older than 90 days."

    def handle(self, *args, **options):
        now = timezone.now()
        try:
            with transaction.atomic():
                RateLimitLock.objects.select_for_update().get(pk=1)
                expired_reports, _ = ShareReport.objects.filter(
                    expires_at__lte=now
                ).delete()
                old_feedback, _ = Feedback.objects.filter(
                    created_at__lte=now - timedelta(days=90)
                ).delete()
        except (DatabaseError, ImproperlyConfigured, RateLimitLock.DoesNotExist) as exc:
            raise CommandError("Expired-data cleanup could not reach configured storage.") from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Deleted {expired_reports} expired reports and {old_feedback} old feedback records."
            )
        )
