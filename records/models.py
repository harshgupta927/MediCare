from django.conf import settings
from django.db import models
from django.utils import timezone


class MedicalRecord(models.Model):
    class Category(models.TextChoices):
        LAB = "LAB", "Lab report"
        IMAGING = "IMAGING", "Imaging and diagnostics"
        SUMMARY = "SUMMARY", "Visit summary"
        OTHER = "OTHER", "Other record"

    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="medical_records")
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="authored_medical_records",
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=12, choices=Category.choices, default=Category.OTHER)
    description = models.TextField(blank=True)
    document = models.FileField(upload_to="patient_records/%Y/%m/", blank=True)
    recorded_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_at", "-pk"]

    def __str__(self):
        return f"{self.title} ({self.patient})"


class Consultation(models.Model):
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="consultations_as_doctor")
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="consultations_as_patient")
    appointment = models.OneToOneField(
        "appointments.Appointment",
        on_delete=models.SET_NULL,
        related_name="consultation",
        null=True,
        blank=True,
    )
    diagnosis = models.CharField(max_length=200)
    notes = models.TextField(blank=True)
    follow_up_advice = models.TextField(blank=True)
    occurred_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-occurred_at", "-pk"]

    def __str__(self):
        return f"Consultation for {self.patient}: {self.diagnosis}"


class Prescription(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"

    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="prescriptions")
    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="issued_prescriptions")
    appointment = models.ForeignKey(
        "appointments.Appointment",
        on_delete=models.SET_NULL,
        related_name="prescriptions",
        null=True,
        blank=True,
    )
    consultation = models.OneToOneField(
        Consultation,
        on_delete=models.SET_NULL,
        related_name="prescription",
        null=True,
        blank=True,
    )
    diagnosis = models.CharField(max_length=200)
    medication_details = models.TextField()
    medications = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    prescribed_at = models.DateTimeField(default=timezone.now)
    valid_until = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-prescribed_at", "-pk"]

    def __str__(self):
        return f"Prescription {self.pk} for {self.patient}"


class Conversation(models.Model):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="care_conversations")
    doctor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="patient_conversations",
        null=True,
        blank=True,
    )
    subject = models.CharField(max_length=160, default="Care support")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-updated_at", "-pk"]

    @property
    def contact_name(self):
        if self.doctor_id:
            return self.doctor.get_full_name() or self.doctor.email
        return "MediCare Care Desk"

    def __str__(self):
        return f"{self.patient} — {self.subject}"


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="sent_care_messages",
        null=True,
        blank=True,
    )
    body = models.TextField(max_length=4000)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "pk"]

    def __str__(self):
        return f"Message in conversation {self.conversation_id}"


class Notification(models.Model):
    class Category(models.TextChoices):
        APPOINTMENT = "APPOINTMENT", "Appointments"
        CLINICAL = "CLINICAL", "Prescriptions and records"
        MESSAGE = "MESSAGE", "Messages"
        SYSTEM = "SYSTEM", "System"

    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="care_notifications")
    category = models.CharField(max_length=12, choices=Category.choices, default=Category.SYSTEM)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    appointment = models.ForeignKey("appointments.Appointment", on_delete=models.SET_NULL, null=True, blank=True, related_name="notifications")
    medical_record = models.ForeignKey(MedicalRecord, on_delete=models.SET_NULL, null=True, blank=True, related_name="notifications")
    prescription = models.ForeignKey(Prescription, on_delete=models.SET_NULL, null=True, blank=True, related_name="notifications")
    conversation = models.ForeignKey(Conversation, on_delete=models.SET_NULL, null=True, blank=True, related_name="notifications")
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.title} ({self.patient})"


class DoctorNotification(models.Model):
    class Category(models.TextChoices):
        APPOINTMENT = "APPOINTMENT", "Appointments"
        MESSAGE = "MESSAGE", "Messages"
        CLINICAL = "CLINICAL", "Clinical updates"
        SYSTEM = "SYSTEM", "System"

    doctor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="doctor_notifications")
    category = models.CharField(max_length=12, choices=Category.choices, default=Category.SYSTEM)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    appointment = models.ForeignKey(
        "appointments.Appointment", on_delete=models.CASCADE, null=True, blank=True, related_name="doctor_notifications"
    )
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, null=True, blank=True, related_name="doctor_notifications"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.title} ({self.doctor})"
