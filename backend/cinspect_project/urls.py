from django.urls import path

from health.views import check, create_feedback, create_share, health, read_share


urlpatterns = [
    path("api/health", health, name="health"),
    path("api/check", check, name="check"),
    path("api/share", create_share, name="create-share"),
    path("api/share/<uuid:report_id>", read_share, name="read-share"),
    path("api/feedback", create_feedback, name="create-feedback"),
]
