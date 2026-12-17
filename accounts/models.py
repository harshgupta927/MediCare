from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models


class HealthcareUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", "ADMIN")
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        PATIENT = "PATIENT", "Patient"
        DOCTOR = "DOCTOR", "Doctor"
        ADMIN = "ADMIN", "Administrator"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.PATIENT)
    # Kept for compatibility with the original Supabase User table. Patient
    # contact details are also stored on the Patient profile.
    phone = models.CharField(max_length=24, blank=True, default="")
    objects = HealthcareUserManager()

    def __str__(self):
        return self.get_full_name() or self.email


class Patient(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="patient_profile")
    phone = models.CharField(max_length=24)
    date_of_birth = models.DateField()
    address = models.TextField()
    profile_photo = models.ImageField(upload_to="patient_profiles/%Y/%m/", blank=True)

    def __str__(self):
        return f"Patient: {self.user}"


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Doctor(models.Model):
    class VerificationStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="doctor_profile")
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="doctors")
    qualification = models.CharField(max_length=255)
    license_number = models.CharField(max_length=100, unique=True)
    profile_photo = models.ImageField(upload_to="doctor_profiles/%Y/%m/", blank=True)
    license_document = models.FileField(upload_to="doctor_verification/%Y/%m/", blank=True)
    verification_status = models.CharField(
        max_length=10,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
    )

    def __str__(self):
        return f"Dr. {self.user.get_full_name()} ({self.department})"
