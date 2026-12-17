from django.urls import path

from . import views

app_name = "doctors"

urlpatterns = [
    path("profile/", views.doctor_profile, name="profile"),
    path("dashboard/", views.doctor_dashboard, name="dashboard"),
    path("availability/", views.doctor_availability, name="availability"),
    path("calendar/", views.doctor_calendar, name="calendar"),
    path("consultation/", views.doctor_consultation, name="consultation"),
    path("prescriptions/", views.doctor_prescriptions, name="prescriptions"),
    path("messages/", views.doctor_messages, name="messages"),
    path("notifications/", views.doctor_notifications, name="notifications"),
    path("notifications/read-all/", views.mark_all_doctor_notifications_read, name="mark_all_notifications_read"),
    path("notifications/<int:notification_id>/read/", views.mark_doctor_notification_read, name="mark_notification_read"),
    path("appointments/", views.doctor_appointments, name="appointments"),
    path("appointments/<int:appointment_id>/<str:action>/", views.update_appointment, name="update_appointment"),
    path("find/", views.find_doctors, name="find"),
]
