from django.db import models

from django.conf import settings


class Appointment(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending approval"
        CONFIRMED = "CONFIRMED", "Confirmed"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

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
            models.UniqueConstraint(fields=["doctor", "scheduled_at"], name="unique_active_doctor_appointment_slot"),
        ]

    def __str__(self):
        return f"{self.patient} — {self.scheduled_at:%Y-%m-%d %H:%M}"
