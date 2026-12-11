from django.shortcuts import render

from accounts.models import Doctor, User
from accounts.views import role_required


@role_required(User.Role.DOCTOR)
def doctor_dashboard(request):
    doctor = Doctor.objects.filter(user=request.user).select_related("department").first()
    return render(request, "doctors/doctor_dashboard.html", {
        "doctor": doctor,
        "pending_approval": not doctor or doctor.verification_status != Doctor.VerificationStatus.APPROVED,
        "sidebar_template": "components/doctor_sidebar.html",
    })


