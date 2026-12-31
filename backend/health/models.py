import uuid

from django.db import models
from django.utils import timezone


class RateLimitLock(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True)


class ShareReport(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    text = models.TextField()
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    expires_at = models.DateTimeField(db_index=True)


class Feedback(models.Model):
    identifier = models.TextField(blank=True)
    message = models.CharField(max_length=1000)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
