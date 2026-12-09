from django.shortcuts import render

from accounts.models import User
from accounts.views import role_required


@role_required(User.Role.PATIENT)
def patient_dashboard(request):
    return render(request, "appointments/patient_dashboard.html", {
        "sidebar_template": "components/patient_sidebar.html",
    })
