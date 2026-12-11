from django.shortcuts import render
from django.utils import timezone

from appointments.models import Appointment
from accounts.models import Doctor, User
from accounts.views import role_required


@role_required(User.Role.DOCTOR)
def doctor_dashboard(request):
    doctor = Doctor.objects.filter(user=request.user).select_related("department").first()
    appointments = Appointment.objects.filter(doctor=request.user).select_related("patient")
    today = timezone.localdate()
    today_appointments = appointments.filter(scheduled_at__date=today)
    return render(request, "doctors/doctor_dashboard.html", {
        "doctor": doctor,
        "pending_approval": not doctor or doctor.verification_status != Doctor.VerificationStatus.APPROVED,
        "sidebar_template": "components/doctor_sidebar.html",
        "today_appointments": today_appointments,
        "today_visits_count": today_appointments.count(),
        "total_patients_count": appointments.values("patient_id").distinct().count(),
        "upcoming_count": appointments.filter(scheduled_at__gte=timezone.now()).exclude(
            status__in=[Appointment.Status.CANCELLED, Appointment.Status.COMPLETED]
        ).count(),
        "completed_count": appointments.filter(status=Appointment.Status.COMPLETED).count(),
        "pending_count": appointments.filter(status=Appointment.Status.PENDING).count(),
    })


