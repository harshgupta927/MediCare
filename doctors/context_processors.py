from appointments.models import Appointment
from records.models import DoctorNotification, Message
from accounts.models import Doctor, Patient, User


def doctor_sidebar_counts(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}
    if user.role == User.Role.PATIENT:
        patient_profile = Patient.objects.filter(user=user).first()
        patient_name = user.get_full_name() or user.email
        return {
            "patient_profile": patient_profile,
            "patient_name": patient_name,
            "patient_initials": "".join(part[0].upper() for part in patient_name.split()[:2]),
        }
    if user.role != User.Role.DOCTOR:
        return {}
    return {
        "doctor_profile": Doctor.objects.filter(user=user).select_related("department").first(),
        "doctor_unread_message_count": Message.objects.filter(
            conversation__doctor=user, read_at__isnull=True
        ).exclude(sender=user).count(),
        "doctor_unread_notification_count": DoctorNotification.objects.filter(
            doctor=user, read_at__isnull=True
        ).count(),
        "pending_count": Appointment.objects.filter(
            doctor=user, status=Appointment.Status.PENDING
        ).count(),
    }
