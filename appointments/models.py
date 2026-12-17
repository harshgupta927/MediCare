from django.db import models
from django.db.models import Q

from django.conf import settings
from accounts.models import Doctor


class Appointment(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending approval"
        CONFIRMED = "CONFIRMED", "Confirmed"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No-show"

    # The existing appointments table links both roles to accounts_user.
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="patient_appointments")
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="doctor_appointments")
    scheduled_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["doctor", "scheduled_at"],
                condition=~Q(status="CANCELLED"),
                name="unique_active_doctor_appointment_slot",
            ),
        ]

    def __str__(self):
        return f"{self.patient} — {self.scheduled_at:%Y-%m-%d %H:%M}"


class DoctorAvailability(models.Model):
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="availability_slots")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at"]
        constraints = [
            models.UniqueConstraint(fields=["doctor", "starts_at"], name="unique_doctor_availability_start"),
        ]

    def __str__(self):
        return f"{self.doctor} available {self.starts_at:%Y-%m-%d %H:%M}"


class DoctorBlockedDate(models.Model):
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name="blocked_dates")
    date = models.DateField()
    reason = models.CharField(max_length=120, blank=True, default="Holiday")

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(fields=["doctor", "date"], name="unique_doctor_blocked_date"),
        ]

    def __str__(self):
        return f"{self.doctor} unavailable {self.date}"
