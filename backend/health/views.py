from datetime import timedelta

from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError, transaction
from django.utils import timezone
from decoder import decode_lines
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from health.models import Feedback, RateLimitLock, ShareReport


MAX_LINE_COUNT = 5000
MAX_TEXT_SIZE = 1024 * 1024
MAX_REPORTS = 200
REPORTS_PER_HOUR = 20
FEEDBACK_PER_HOUR = 50
REPORT_LIFETIME = timedelta(days=30)
FEEDBACK_LIFETIME = timedelta(days=90)


def _decode_payload(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
        return None, Response(
            {
                "error": {
                    "code": "INVALID_REQUEST",
                    "message": "Request body must contain a string field named text.",
                }
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    text = payload["text"]
    text_size = len(text.encode("utf-8", errors="surrogatepass"))
    if text_size > MAX_TEXT_SIZE:
        return None, Response(
            {
                "error": {
                    "code": "REQUEST_TOO_LARGE",
                    "message": "Input exceeds the maximum request size.",
                    "limit": MAX_TEXT_SIZE,
                    "received": text_size,
                }
            },
            status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        )

    normalized_newlines = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized_newlines = normalized_newlines.rstrip("\n")
    if not normalized_newlines.strip():
        return (
            {
                "results": [],
                "line_count": 0,
                "summary": {
                    "total": 0,
                    "valid": 0,
                    "invalid": 0,
                    "warnings": 0,
                },
            },
            None,
        )

    lines = normalized_newlines.split("\n")
    line_count = len(lines)
    if line_count > MAX_LINE_COUNT:
        return None, Response(
            {
                "error": {
                    "code": "TOO_MANY_LINES",
                    "message": "Input exceeds the maximum of 5000 lines.",
                    "limit": MAX_LINE_COUNT,
                    "received": line_count,
                }
            },
            status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
        )

    decoded_lines = decode_lines(lines)
    results = [
        result
        for line, result in zip(lines, decoded_lines)
        if line.strip()
    ]
    total = len(results)
    invalid = sum(result["status"] == "invalid" for result in results)
    warnings = sum(bool(result["warnings"]) for result in results)
    return (
        {
            "results": results,
            "line_count": line_count,
            "summary": {
                "total": total,
                "valid": total - invalid,
                "invalid": invalid,
                "warnings": warnings,
            },
        },
        None,
    )


def _error(code, message, response_status):
    return Response(
        {"error": {"code": code, "message": message}},
        status=response_status,
    )


def _storage_unavailable():
    return _error(
        "STORAGE_UNAVAILABLE",
        "Sharing and feedback storage is unavailable right now. Please try again later.",
        status.HTTP_503_SERVICE_UNAVAILABLE,
    )


def _delete_expired_data(now):
    ShareReport.objects.filter(expires_at__lte=now).delete()
    Feedback.objects.filter(created_at__lte=now - FEEDBACK_LIFETIME).delete()


def _acquire_write_lock():
    return RateLimitLock.objects.select_for_update().get(pk=1)


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})


@api_view(["POST"])
def check(request):
    body, error_response = _decode_payload(request.data)
    return error_response or Response(body)


@api_view(["POST"])
def create_share(request):
    body, error_response = _decode_payload(request.data)
    if error_response:
        return error_response

    text = request.data["text"]
    now = timezone.now()
    try:
        with transaction.atomic():
            _acquire_write_lock()
            active_reports = ShareReport.objects.filter(expires_at__gt=now).count()
            if active_reports >= MAX_REPORTS:
                return _error(
                    "STORAGE_FULL",
                    "Share storage is full. Try again after older reports expire.",
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            recent_reports = ShareReport.objects.filter(
                created_at__gte=now - timedelta(hours=1)
            ).count()
            if recent_reports >= REPORTS_PER_HOUR:
                return _error(
                    "RATE_LIMITED",
                    "The global share limit has been reached. Please try again later.",
                    status.HTTP_429_TOO_MANY_REQUESTS,
                )
            _delete_expired_data(now)
            report = ShareReport.objects.create(
                text=text,
                created_at=now,
                expires_at=now + REPORT_LIFETIME,
            )
    except (DatabaseError, ImproperlyConfigured, RateLimitLock.DoesNotExist):
        return _storage_unavailable()

    return Response(
        {
            "id": str(report.id),
            "expires_at": report.expires_at,
            "line_count": body["line_count"],
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
def read_share(request, report_id):
    try:
        report = ShareReport.objects.get(pk=report_id)
    except ShareReport.DoesNotExist:
        return _error(
            "SHARE_NOT_FOUND",
            "This shared report has expired or does not exist.",
            status.HTTP_404_NOT_FOUND,
        )
    except (DatabaseError, ImproperlyConfigured):
        return _storage_unavailable()

    if report.expires_at <= timezone.now():
        return _error(
            "SHARE_NOT_FOUND",
            "This shared report has expired or does not exist.",
            status.HTTP_404_NOT_FOUND,
        )

    body, error_response = _decode_payload({"text": report.text})
    if error_response:
        return error_response
    body["expires_at"] = report.expires_at
    return Response(body)


@api_view(["POST"])
def create_feedback(request):
    payload = request.data
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("identifier"), str)
        or not isinstance(payload.get("message"), str)
    ):
        return _error(
            "INVALID_REQUEST",
            "Request body must contain string fields named identifier and message.",
            status.HTTP_400_BAD_REQUEST,
        )

    identifier = payload["identifier"]
    message = payload["message"]
    if len(message) > 1000:
        return _error(
            "MESSAGE_TOO_LONG",
            "Feedback message must be 1,000 characters or fewer.",
            status.HTTP_400_BAD_REQUEST,
        )
    if not message.strip():
        return _error(
            "INVALID_REQUEST",
            "Feedback message cannot be empty.",
            status.HTTP_400_BAD_REQUEST,
        )

    now = timezone.now()
    try:
        with transaction.atomic():
            _acquire_write_lock()
            recent_feedback = Feedback.objects.filter(
                created_at__gte=now - timedelta(hours=1)
            ).count()
            if recent_feedback >= FEEDBACK_PER_HOUR:
                return _error(
                    "RATE_LIMITED",
                    "The global feedback limit has been reached. Please try again later.",
                    status.HTTP_429_TOO_MANY_REQUESTS,
                )
            _delete_expired_data(now)
            Feedback.objects.create(
                identifier=identifier,
                message=message,
                created_at=now,
            )
    except (DatabaseError, ImproperlyConfigured, RateLimitLock.DoesNotExist):
        return _storage_unavailable()

    return Response({"status": "saved"}, status=status.HTTP_201_CREATED)
