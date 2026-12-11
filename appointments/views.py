import calendar

from django.db.models import Count
from django.db.models.functions import ExtractMonth
from django.shortcuts import render
from django.utils import timezone

from accounts.models import Patient, User
from accounts.views import role_required
from .models import Appointment


@role_required(User.Role.PATIENT)
def patient_dashboard(request):
    patient = Patient.objects.filter(user=request.user).first()
    now = timezone.now()
    appointments = Appointment.objects.filter(patient=patient) if patient else Appointment.objects.none()
    upcoming = appointments.filter(
        scheduled_at__gte=now,
        status__in=(Appointment.Status.PENDING, Appointment.Status.CONFIRMED),
    ).select_related("doctor__user", "doctor__department").order_by("scheduled_at")
    next_appointment = upcoming.first()

    status_counts = {
        row["status"]: row["total"]
        for row in appointments.values("status").annotate(total=Count("id"))
    }
    total_appointments = sum(status_counts.values())
    upcoming_count = upcoming.count()
    completed_count = status_counts.get(Appointment.Status.COMPLETED, 0)
    pending_count = status_counts.get(Appointment.Status.PENDING, 0)
    cancelled_count = status_counts.get(Appointment.Status.CANCELLED, 0)

    status_styles = {
        Appointment.Status.CONFIRMED: ("Confirmed", "#2563EB"),
        Appointment.Status.PENDING: ("Pending", "#F59E0B"),
        Appointment.Status.COMPLETED: ("Completed", "#16A34A"),
        Appointment.Status.CANCELLED: ("Cancelled", "#DC2626"),
    }
    circumference = 351.86
    offset = 0.0
    status_segments = []
    for status, (label, color) in status_styles.items():
        count = status_counts.get(status, 0)
        length = circumference * count / total_appointments if total_appointments else 0
        status_segments.append({
            "label": label,
            "color": color,
            "count": count,
            "dash_length": round(length, 2),
            "dash_offset": round(-offset, 2),
        })
        offset += length

    month_counts = {
        row["month"]: row["total"]
        for row in appointments.filter(scheduled_at__year=now.year)
        .annotate(month=ExtractMonth("scheduled_at"))
        .values("month")
        .annotate(total=Count("id"))
    }
    max_month_count = max(month_counts.values(), default=0)
    monthly_appointments = [
        {
            "label": calendar.month_abbr[month],
            "count": month_counts.get(month, 0),
            "height": round(month_counts.get(month, 0) * 100 / max_month_count) if max_month_count else 0,
        }
        for month in range(1, 13)
    ]

    full_name = request.user.get_full_name().strip() or request.user.email
    name_parts = full_name.split()
    initials = "".join(part[0] for part in name_parts[:2]).upper() or "P"
    age = None
    location = ""
    if patient:
        today = timezone.localdate()
        age = today.year - patient.date_of_birth.year - (
            (today.month, today.day) < (patient.date_of_birth.month, patient.date_of_birth.day)
        )
        address_parts = [part.strip() for part in patient.address.split(",") if part.strip()]
        location = ", ".join(address_parts[-2:])
    summary_parts = []
    if age is not None:
        summary_parts.append(f"Age {age}")
    if location:
        summary_parts.append(location)
    patient_summary = " • ".join(summary_parts) or "Your patient profile is ready"

    return render(request, "appointments/patient_dashboard.html", {
        "sidebar_template": "components/patient_sidebar.html",
        "patient": patient,
        "patient_name": full_name,
        "patient_initials": initials,
        "patient_age": age,
        "patient_location": location,
        "patient_summary": patient_summary,
        "total_appointments": total_appointments,
        "upcoming_count": upcoming_count,
        "completed_count": completed_count,
        "pending_count": pending_count,
        "cancelled_count": cancelled_count,
        "next_appointment": next_appointment,
        "recent_appointments": appointments.select_related("doctor__user", "doctor__department").order_by("-scheduled_at")[:5],
        "monthly_appointments": monthly_appointments,
        "status_segments": status_segments,
        "chart_circumference": circumference,
        "dashboard_year": now.year,
    })
