from django.shortcuts import render

from accounts.models import User
from accounts.views import role_required


def home(request):
    return render(request, "core/landing.html")


def coming_soon(request):
    return render(request, "core/coming_soon.html", {"return_url": "core:home"})


@role_required(User.Role.ADMIN)
def admin_dashboard(request):
    return render(request, "admin_panel/admin_dashboard.html", {
        "sidebar_template": "components/admin_sidebar.html",
    })
