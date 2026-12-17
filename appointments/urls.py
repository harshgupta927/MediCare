from django.urls import path

from . import views

app_name = "appointments"

urlpatterns = [
    path("dashboard/", views.patient_dashboard, name="patient_dashboard"),
    path("book/", views.book_appointment, name="book"),
    path("calendar/", views.patient_calendar, name="calendar"),
    path("my-appointments/", views.my_appointments, name="list"),
    path("<int:appointment_id>/cancel/", views.cancel_appointment, name="cancel"),
]
