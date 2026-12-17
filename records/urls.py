from django.urls import path

from . import views

app_name = "records"

urlpatterns = [
    path("", views.index, name="index"),
    path("prescriptions/", views.prescriptions, name="prescriptions"),
    path("messages/", views.patient_messages, name="messages"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/read-all/", views.mark_all_notifications_read, name="mark_all_notifications_read"),
    path("notifications/<int:notification_id>/read/", views.mark_notification_read, name="mark_notification_read"),
    path("<int:record_id>/document/", views.document, name="document"),
]
