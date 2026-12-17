import calendar
import csv

from django.contrib import messages
from django.db.models.deletion import ProtectedError
from django.db.models import Count, Prefetch, Q
from django.db.models.functions import ExtractMonth, TruncMonth
from django.http import FileResponse, Http404, HttpResponse
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from accounts.models import Department, Doctor, Patient, User
from accounts.views import role_required
from appointments.models import Appointment
from records.models import DoctorNotification
from .models import AuditLog, PlatformSettings, record_audit_event


def home(request):
    return render(request, "core/landing.html")


def coming_soon(request):
    return render(request, "core/coming_soon.html", {"return_url": "core:home"})


@role_required(User.Role.ADMIN)
def admin_dashboard(request):
    today = timezone.localdate()
    total_patients = User.objects.filter(role=User.Role.PATIENT).count()
    total_doctors = Doctor.objects.count()
    approved_doctors = Doctor.objects.filter(verification_status=Doctor.VerificationStatus.APPROVED).count()
    pending_doctors = Doctor.objects.filter(verification_status=Doctor.VerificationStatus.PENDING)
    appointments = Appointment.objects.all()
    monthly_appointments = {
        row["month"]: row["total"]
        for row in appointments.filter(scheduled_at__year=today.year)
        .annotate(month=ExtractMonth("scheduled_at")).values("month").annotate(total=Count("id"))
    }
    monthly_patients = {
        row["month"]: row["total"]
        for row in User.objects.filter(role=User.Role.PATIENT, date_joined__year=today.year)
        .annotate(month=ExtractMonth("date_joined")).values("month").annotate(total=Count("id"))
    }
    monthly_data = [{
        "label": calendar.month_abbr[month],
        "appointments": monthly_appointments.get(month, 0),
        "patients": monthly_patients.get(month, 0),
    } for month in range(1, today.month + 1)]
    chart_max = max((max(row["appointments"], row["patients"]) for row in monthly_data), default=0) or 1
    appointment_points = []
    patient_points = []
    for index, row in enumerate(monthly_data):
        x = round(60 + index * (515 / max(len(monthly_data) - 1, 1)))
        row["appointments_y"] = round(165 - row["appointments"] * 140 / chart_max)
        row["patients_y"] = round(165 - row["patients"] * 140 / chart_max)
        appointment_points.append(f"{x},{row['appointments_y']}")
        patient_points.append(f"{x},{row['patients_y']}")
        row["x"] = x
    departments = list(Department.objects.annotate(
        appointment_count=Count("doctors__user__doctor_appointments")
    ).order_by("-appointment_count", "name")[:5])
    max_department_count = max((item.appointment_count for item in departments), default=0) or 1
    for department in departments:
        department.bar_percent = round(department.appointment_count * 100 / max_department_count)
    pending_count = pending_doctors.count()
    status_counts = {
        row["status"]: row["total"] for row in appointments.values("status").annotate(total=Count("id"))
    }
    return render(request, "admin_panel/admin_dashboard.html", {
        "sidebar_template": "components/admin_sidebar.html",
        "total_patients": total_patients,
        "total_doctors": total_doctors,
        "approved_doctors": approved_doctors,
        "pending_doctors": pending_count,
        "total_appointments": appointments.count(),
        "completed_appointments": status_counts.get(Appointment.Status.COMPLETED, 0),
        "cancelled_appointments": status_counts.get(Appointment.Status.CANCELLED, 0),
        "monthly_data": monthly_data,
        "appointment_points": " ".join(appointment_points),
        "patient_points": " ".join(patient_points),
        "chart_max": chart_max,
        "chart_mid": round(chart_max / 2),
        "chart_year": today.year,
        "departments": departments,
        "pending_doctor_list": pending_doctors.select_related("user", "department").order_by("user__date_joined"),
    })


@role_required(User.Role.ADMIN)
@require_POST
def review_doctor(request, doctor_id):
    doctor = get_object_or_404(Doctor.objects.select_related("user"), pk=doctor_id)
    action = request.POST.get("action")
    target = {
        "approve": Doctor.VerificationStatus.APPROVED,
        "reject": Doctor.VerificationStatus.REJECTED,
    }.get(action)
    if not target:
        messages.error(request, "Choose approve or reject for this doctor.")
    elif doctor.verification_status != Doctor.VerificationStatus.PENDING:
        messages.info(request, "This doctor’s verification request has already been reviewed.")
    else:
        doctor.verification_status = target
        doctor.save(update_fields=["verification_status"])
        record_audit_event(
            actor=request.user,
            action=f"DOCTOR_{target}",
            target=f"{doctor.user.get_full_name() or doctor.user.email} ({doctor.license_number})",
        )
        DoctorNotification.objects.create(
            doctor=doctor.user,
            category=DoctorNotification.Category.SYSTEM,
            title=f"Doctor verification {target.lower()}",
            body=f"Your MediCare doctor account was {target.lower()} by the administrator.",
        )
        messages.success(request, f"{doctor.user.get_full_name() or doctor.user.email} was {target.lower()}.")
    return redirect("core:admin_dashboard")


@role_required(User.Role.ADMIN)
def admin_export_csv(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="medicare-admin-summary.csv"'
    writer = csv.writer(response)
    writer.writerow(["Metric", "Count"])
    writer.writerow(["Patients", User.objects.filter(role=User.Role.PATIENT).count()])
    writer.writerow(["Doctors", Doctor.objects.count()])
    writer.writerow(["Approved doctors", Doctor.objects.filter(verification_status=Doctor.VerificationStatus.APPROVED).count()])
    writer.writerow(["Pending doctor verification", Doctor.objects.filter(verification_status=Doctor.VerificationStatus.PENDING).count()])
    writer.writerow(["Appointments", Appointment.objects.count()])
    writer.writerow(["Completed appointments", Appointment.objects.filter(status=Appointment.Status.COMPLETED).count()])
    writer.writerow(["Cancelled appointments", Appointment.objects.filter(status=Appointment.Status.CANCELLED).count()])
    return response


def _reports_period(request):
    today = timezone.localdate()
    period = request.GET.get("period", "6m")
    if period not in {"6m", "year"}:
        period = "6m"
    if period == "year":
        start = today.replace(month=1, day=1)
    else:
        start_year, start_month = today.year, today.month - 5
        while start_month <= 0:
            start_year -= 1
            start_month += 12
        start = today.replace(year=start_year, month=start_month, day=1)
    months = []
    year, month = start.year, start.month
    while (year, month) <= (today.year, today.month):
        months.append((year, month))
        month += 1
        if month == 13:
            year, month = year + 1, 1
    return period, start, today, months


@role_required(User.Role.ADMIN)
def admin_reports(request):
    period, start, today, months = _reports_period(request)
    appointments = Appointment.objects.filter(scheduled_at__date__gte=start, scheduled_at__date__lte=today)
    total = appointments.count()
    status_counts = {row["status"]: row["count"] for row in appointments.values("status").annotate(count=Count("id"))}
    completed = status_counts.get(Appointment.Status.COMPLETED, 0)
    upcoming = sum(status_counts.get(status, 0) for status in (Appointment.Status.PENDING, Appointment.Status.CONFIRMED))
    cancelled = status_counts.get(Appointment.Status.CANCELLED, 0)
    no_show = status_counts.get(Appointment.Status.NO_SHOW, 0)
    previous_start = start.replace(year=start.year - 1)
    previous_end = today.replace(year=today.year - 1)
    current_patients = User.objects.filter(role=User.Role.PATIENT, date_joined__date__gte=start, date_joined__date__lte=today).count()
    previous_patients = User.objects.filter(role=User.Role.PATIENT, date_joined__date__gte=previous_start, date_joined__date__lte=previous_end).count()
    growth = round((current_patients - previous_patients) * 100 / previous_patients, 1) if previous_patients else None

    patient_months = {(row["month"].year, row["month"].month): row["count"] for row in User.objects.filter(
        role=User.Role.PATIENT, date_joined__date__gte=start, date_joined__date__lte=today
    ).annotate(month=TruncMonth("date_joined")).values("month").annotate(count=Count("id"))}
    doctor_months = {(row["month"].year, row["month"].month): row["count"] for row in User.objects.filter(
        role=User.Role.DOCTOR, date_joined__date__gte=start, date_joined__date__lte=today
    ).annotate(month=TruncMonth("date_joined")).values("month").annotate(count=Count("id"))}
    appointment_months = {(row["month"].year, row["month"].month): row["count"] for row in appointments.annotate(
        month=TruncMonth("scheduled_at")
    ).values("month").annotate(count=Count("id"))}
    chart_data = [{"label": calendar.month_abbr[month], "patients": patient_months.get((year, month), 0),
                   "doctors": doctor_months.get((year, month), 0), "appointments": appointment_months.get((year, month), 0)}
                  for year, month in months]
    chart_max = max((max(row["patients"], row["doctors"], row["appointments"]) for row in chart_data), default=0) or 1
    for index, row in enumerate(chart_data):
        row["x"] = round(45 + index * (510 / max(len(chart_data) - 1, 1)))
        for key in ("patients", "doctors", "appointments"):
            row[f"{key}_y"] = round(150 - row[key] * 125 / chart_max)

    doctors = list(Doctor.objects.select_related("user", "department").annotate(
        visits=Count("user__doctor_appointments", filter=Q(user__doctor_appointments__scheduled_at__date__gte=start,
                                                             user__doctor_appointments__scheduled_at__date__lte=today)),
        completed_visits=Count("user__doctor_appointments", filter=Q(
            user__doctor_appointments__scheduled_at__date__gte=start,
            user__doctor_appointments__scheduled_at__date__lte=today,
            user__doctor_appointments__status=Appointment.Status.COMPLETED)),
    ).order_by("-completed_visits", "-visits", "user__last_name")[:8])
    for doctor in doctors:
        doctor.completion_rate = round(doctor.completed_visits * 100 / doctor.visits) if doctor.visits else 0

    return render(request, "admin_panel/admin_reports.html", {
        "sidebar_template": "components/admin_sidebar.html", "period": period,
        "period_label": f"{start:%b}–{today:%b %Y}" if period == "6m" else str(today.year),
        "total_appointments": total, "total_patients": User.objects.filter(role=User.Role.PATIENT).count(),
        "completed": completed, "upcoming": upcoming, "cancelled": cancelled, "no_show": no_show,
        "completion_rate": round(completed * 100 / total) if total else 0,
        "patient_growth": growth, "chart_data": chart_data, "chart_max": chart_max,
        "doctors": doctors, "no_appointment_data": total == 0,
    })


@role_required(User.Role.ADMIN)
def admin_reports_export(request):
    period, start, today, months = _reports_period(request)
    appointments = Appointment.objects.filter(scheduled_at__date__gte=start, scheduled_at__date__lte=today)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="medicare-reports-{today:%Y-%m-%d}.csv"'
    writer = csv.writer(response)
    writer.writerow(["MediCare Reports & Analytics", f"{start:%Y-%m-%d} to {today:%Y-%m-%d}"])
    writer.writerow(["Metric", "Count"])
    writer.writerow(["Patients registered in period", User.objects.filter(role=User.Role.PATIENT, date_joined__date__gte=start, date_joined__date__lte=today).count()])
    writer.writerow(["Appointments scheduled in period", appointments.count()])
    for status, count in appointments.values_list("status").annotate(count=Count("id")):
        writer.writerow([f"Appointments: {status}", count])
    writer.writerow([])
    writer.writerow(["Doctor", "Department", "Appointments", "Completed", "Completion rate (%)"])
    for doctor in Doctor.objects.select_related("user", "department").annotate(
        visits=Count("user__doctor_appointments", filter=Q(user__doctor_appointments__scheduled_at__date__gte=start,
                                                             user__doctor_appointments__scheduled_at__date__lte=today)),
        done=Count("user__doctor_appointments", filter=Q(user__doctor_appointments__scheduled_at__date__gte=start,
                                                           user__doctor_appointments__scheduled_at__date__lte=today,
                                                           user__doctor_appointments__status=Appointment.Status.COMPLETED)),
    ).order_by("user__last_name"):
        rate = round(doctor.done * 100 / doctor.visits) if doctor.visits else 0
        writer.writerow([doctor.user.get_full_name() or doctor.user.email, doctor.department.name if doctor.department else "", doctor.visits, doctor.done, rate])
    return response


@role_required(User.Role.ADMIN)
def admin_departments(request):
    departments = list(Department.objects.annotate(
        doctor_count=Count("doctors", distinct=True),
        appointment_count=Count("doctors__user__doctor_appointments", distinct=True),
    ).prefetch_related(Prefetch(
        "doctors",
        queryset=Doctor.objects.filter(verification_status=Doctor.VerificationStatus.APPROVED)
        .select_related("user").order_by("user__last_name", "user__first_name"),
    )).order_by("name"))
    for department in departments:
        department.head_doctor = next(iter(department.doctors.all()), None)
    return render(request, "admin_panel/admin_departments.html", {
        "sidebar_template": "components/admin_sidebar.html",
        "departments": departments,
        "department_count": len(departments),
        "pending_doctors": Doctor.objects.filter(verification_status=Doctor.VerificationStatus.PENDING).count(),
    })


@role_required(User.Role.ADMIN)
@require_POST
def admin_department_create(request):
    name = request.POST.get("name", "").strip()
    description = request.POST.get("description", "").strip()
    if not name:
        messages.error(request, "Enter a department name.")
    elif Department.objects.filter(name__iexact=name).exists():
        messages.error(request, "A department with that name already exists.")
    else:
        Department.objects.create(name=name, description=description)
        record_audit_event(actor=request.user, action="DEPARTMENT_CREATED", target=name)
        messages.success(request, f"{name} department was created.")
    return redirect("core:admin_departments")


@role_required(User.Role.ADMIN)
@require_POST
def admin_department_update(request, department_id):
    department = get_object_or_404(Department, pk=department_id)
    name = request.POST.get("name", "").strip()
    if not name:
        messages.error(request, "Department name cannot be empty.")
    elif Department.objects.filter(name__iexact=name).exclude(pk=department.pk).exists():
        messages.error(request, "Another department already uses that name.")
    else:
        old_name = department.name
        department.name = name
        department.description = request.POST.get("description", "").strip()
        department.save(update_fields=["name", "description"])
        record_audit_event(actor=request.user, action="DEPARTMENT_UPDATED", target=f"{old_name} → {department.name}")
        messages.success(request, f"{department.name} was updated.")
    return redirect("core:admin_departments")


@role_required(User.Role.ADMIN)
@require_POST
def admin_department_delete(request, department_id):
    department = get_object_or_404(Department, pk=department_id)
    name = department.name
    try:
        department.delete()
    except ProtectedError:
        messages.error(request, f"{name} cannot be deleted while doctors are assigned to it.")
    else:
        record_audit_event(actor=request.user, action="DEPARTMENT_DELETED", target=name)
        messages.success(request, f"{name} department was deleted.")
    return redirect("core:admin_departments")


def _filtered_audit_logs(request):
    logs = AuditLog.objects.select_related("actor")
    role = request.GET.get("role", "").upper()
    if role in User.Role.values:
        logs = logs.filter(actor_role=role)
    else:
        role = ""
    query = request.GET.get("q", "").strip()
    if query:
        logs = logs.filter(Q(actor_email__icontains=query) | Q(action__icontains=query) | Q(target__icontains=query))
    return logs, role, query


@role_required(User.Role.ADMIN)
def admin_audit_logs(request):
    logs, role, query = _filtered_audit_logs(request)
    page = Paginator(logs, 30).get_page(request.GET.get("page"))
    return render(request, "admin_panel/admin_audit_logs.html", {
        "sidebar_template": "components/admin_sidebar.html",
        "page_obj": page,
        "selected_role": role,
        "query": query,
        "total_logs": AuditLog.objects.count(),
        "filtered_count": logs.count(),
    })


@role_required(User.Role.ADMIN)
def admin_audit_logs_export(request):
    logs, _, _ = _filtered_audit_logs(request)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="medicare-audit-logs.csv"'
    writer = csv.writer(response)
    writer.writerow(["Timestamp", "Actor", "Role", "Action", "Target", "Status"])
    for log in logs.iterator():
        writer.writerow([
            timezone.localtime(log.created_at).strftime("%Y-%m-%d %H:%M:%S %Z"),
            log.actor_email or "Unknown",
            log.get_actor_role_display() if log.actor_role in User.Role.values else "Unknown",
            log.action,
            log.target,
            log.get_outcome_display(),
        ])
    return response


@role_required(User.Role.ADMIN)
@require_http_methods(["GET", "POST"])
def admin_settings(request):
    platform_settings, _ = PlatformSettings.objects.get_or_create(pk=1)
    if request.method == "POST":
        network_name = request.POST.get("network_name", "").strip()
        try:
            sla_hours = int(request.POST.get("verification_sla_hours", ""))
        except (TypeError, ValueError):
            sla_hours = 0
        if not network_name or len(network_name) > 150:
            messages.error(request, "Enter a platform name of 1 to 150 characters.")
        elif not 1 <= sla_hours <= 720:
            messages.error(request, "The doctor verification target must be between 1 and 720 hours.")
        else:
            platform_settings.network_name = network_name
            platform_settings.verification_sla_hours = sla_hours
            platform_settings.updated_by = request.user
            platform_settings.save(update_fields=["network_name", "verification_sla_hours", "updated_by", "updated_at"])
            record_audit_event(actor=request.user, action="PLATFORM_SETTINGS_UPDATED", target="Platform and compliance settings")
            messages.success(request, "Platform settings saved.")
            return redirect("core:admin_settings")
    return render(request, "admin_panel/admin_settings.html", {
        "sidebar_template": "components/admin_sidebar.html",
        "pending_doctors": Doctor.objects.filter(verification_status=Doctor.VerificationStatus.PENDING).count(),
        "platform_settings": platform_settings,
    })


@role_required(User.Role.ADMIN)
def admin_directory(request):
    section = request.GET.get("tab", "patients").lower()
    if section not in {"patients", "doctors", "appointments"}:
        section = "patients"
    query = request.GET.get("q", "").strip()

    patients = Patient.objects.select_related("user").annotate(
        visit_count=Count(
            "user__patient_appointments",
            filter=Q(user__patient_appointments__status=Appointment.Status.COMPLETED),
        )
    ).order_by("user__date_joined", "user_id")
    if section == "patients" and query:
        patients = patients.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__email__icontains=query)
            | Q(phone__icontains=query)
        )

    doctors = Doctor.objects.select_related("user", "department").annotate(
        visit_count=Count(
            "user__doctor_appointments",
            filter=Q(user__doctor_appointments__status=Appointment.Status.COMPLETED),
        )
    ).order_by("user__last_name", "user__first_name")
    if section == "doctors" and query:
        doctors = doctors.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__email__icontains=query)
            | Q(license_number__icontains=query)
            | Q(department__name__icontains=query)
        )

    appointments = Appointment.objects.select_related("patient", "doctor").order_by("-scheduled_at", "-pk")
    if section == "appointments" and query:
        appointments = appointments.filter(
            Q(patient__first_name__icontains=query)
            | Q(patient__last_name__icontains=query)
            | Q(patient__email__icontains=query)
            | Q(doctor__first_name__icontains=query)
            | Q(doctor__last_name__icontains=query)
            | Q(doctor__email__icontains=query)
            | Q(reason__icontains=query)
        )

    dataset = {"patients": patients, "doctors": doctors, "appointments": appointments}[section]
    page = Paginator(dataset, 25).get_page(request.GET.get("page"))
    if section == "patients":
        for patient in page.object_list:
            address_parts = [part.strip() for part in patient.address.split(",") if part.strip()]
            patient.city = address_parts[-2] if len(address_parts) > 1 else (address_parts[-1] if address_parts else "Not provided")
            patient.directory_id = f"PAT-{patient.user.date_joined:%Y}-{patient.user_id:04d}"

    return render(request, "admin_panel/admin_directory.html", {
        "sidebar_template": "components/admin_sidebar.html",
        "section": section,
        "query": query,
        "page_obj": page,
        "total_patients": Patient.objects.count(),
        "total_doctors": Doctor.objects.count(),
        "total_appointments": Appointment.objects.count(),
        "pending_doctors": Doctor.objects.filter(verification_status=Doctor.VerificationStatus.PENDING).count(),
    })


@role_required(User.Role.ADMIN)
def admin_doctor_verification(request):
    status = request.GET.get("status", "pending").lower()
    if status not in {"all", "pending", "approved", "rejected"}:
        status = "pending"
    query = request.GET.get("q", "").strip()
    doctors = Doctor.objects.select_related("user", "department").order_by("user__date_joined", "pk")
    status_values = {
        "pending": Doctor.VerificationStatus.PENDING,
        "approved": Doctor.VerificationStatus.APPROVED,
        "rejected": Doctor.VerificationStatus.REJECTED,
    }
    if status != "all":
        doctors = doctors.filter(verification_status=status_values[status])
    if query:
        doctors = doctors.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(user__email__icontains=query)
            | Q(license_number__icontains=query)
            | Q(department__name__icontains=query)
        )
    page = Paginator(doctors, 25).get_page(request.GET.get("page"))
    return render(request, "admin_panel/doctor_verification.html", {
        "sidebar_template": "components/admin_sidebar.html",
        "page_obj": page,
        "selected_status": status,
        "query": query,
        "all_count": Doctor.objects.count(),
        "pending_doctors": Doctor.objects.filter(verification_status=Doctor.VerificationStatus.PENDING).count(),
        "approved_count": Doctor.objects.filter(verification_status=Doctor.VerificationStatus.APPROVED).count(),
        "rejected_count": Doctor.objects.filter(verification_status=Doctor.VerificationStatus.REJECTED).count(),
    })


@role_required(User.Role.ADMIN)
def doctor_credential_document(request, doctor_id):
    doctor = get_object_or_404(Doctor, pk=doctor_id)
    if not doctor.license_document:
        raise Http404("No verification document was uploaded for this doctor.")
    try:
        return FileResponse(doctor.license_document.open("rb"), as_attachment=True)
    except (OSError, ValueError):
        raise Http404("The verification document is unavailable.")
