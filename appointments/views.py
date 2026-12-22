import calendar
from datetime import date, datetime, timedelta

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.db.models.functions import ExtractMonth
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from accounts.models import Department, Doctor, Patient, User
from accounts.views import role_required
from core.models import record_audit_event
from records.models import DoctorNotification, MedicalRecord, Notification, Prescription
from .models import Appointment, DoctorAvailability, DoctorBlockedDate


@role_required(User.Role.PATIENT)
@require_http_methods(["GET", "POST"])
def book_appointment(request):
    doctors = Doctor.objects.filter(
        verification_status=Doctor.VerificationStatus.APPROVED,
        user__is_active=True,
        user__role=User.Role.DOCTOR,
    ).select_related("user", "department").order_by("user__last_name", "user__first_name")
    selected_doctor = request.POST.get("doctor", request.GET.get("doctor", ""))
    selected_at = request.POST.get("scheduled_at", "")
    reason = request.POST.get("reason", "").strip()

    if request.method == "POST":
        doctor = doctors.filter(pk=selected_doctor).first() if selected_doctor.isdigit() else None
        appointment_at = None
        try:
            appointment_at = datetime.fromisoformat(selected_at)
            if timezone.is_naive(appointment_at):
                appointment_at = timezone.make_aware(appointment_at, timezone.get_current_timezone())
        except (TypeError, ValueError):
            pass

        if not doctor:
            messages.error(request, "Choose an approved doctor to continue.")
        elif not appointment_at or appointment_at <= timezone.now():
            messages.error(request, "Choose a valid appointment date and time in the future.")
        elif len(reason) > 255:
            messages.error(request, "The reason for your visit must be 255 characters or fewer.")
        elif not DoctorAvailability.objects.filter(
            doctor__user=doctor.user,
            starts_at=appointment_at,
            starts_at__gt=timezone.now(),
        ).exclude(doctor__blocked_dates__date=appointment_at.date()).exists():
            messages.error(request, "Choose an open time from this doctor's availability calendar.")
        elif Appointment.objects.filter(doctor=doctor.user, scheduled_at=appointment_at).exclude(
            status=Appointment.Status.CANCELLED
        ).exists():
            messages.error(request, "That appointment time is no longer available. Choose another slot.")
        else:
            try:
                with transaction.atomic():
                    appointment = Appointment.objects.create(
                        patient=request.user,
                        doctor=doctor.user,
                        scheduled_at=appointment_at,
                        reason=reason,
                        status=Appointment.Status.PENDING,
                    )
            except IntegrityError:
                messages.error(request, "That doctor already has an appointment at this time. Choose another time.")
            else:
                record_audit_event(
                    actor=request.user,
                    action="APPOINTMENT_BOOKED",
                    target=f"Appointment #{appointment.pk} with Dr. {doctor.user.get_full_name() or doctor.user.email}",
                )
                Notification.objects.create(
                    patient=request.user,
                    category=Notification.Category.APPOINTMENT,
                    title="Appointment request submitted",
                    body=f"Your request with Dr. {doctor.user.get_full_name() or doctor.user.email} is waiting for confirmation.",
                    appointment=appointment,
                )
                DoctorNotification.objects.create(
                    doctor=doctor.user,
                    category=DoctorNotification.Category.APPOINTMENT,
                    title="New appointment request",
                    body=f"{request.user.get_full_name() or request.user.email} requested an appointment on {timezone.localtime(appointment_at):%d %b %Y at %I:%M %p}.",
                    appointment=appointment,
                )
                messages.success(request, "Your appointment request was sent. It is pending doctor confirmation.")
                return redirect("appointments:patient_dashboard")

    selected_doctor_record = doctors.filter(pk=selected_doctor).first() if selected_doctor.isdigit() else None
    initial_step = 5 if request.method == "POST" else (3 if selected_doctor_record else 1)
    slot_rows = DoctorAvailability.objects.filter(
        doctor__verification_status=Doctor.VerificationStatus.APPROVED,
        doctor__user__is_active=True,
        starts_at__gt=timezone.now(),
    ).select_related("doctor").order_by("starts_at")
    booked_at = set(Appointment.objects.filter(
        doctor__in=doctors.values("user_id"), scheduled_at__gte=timezone.now()
    ).exclude(status=Appointment.Status.CANCELLED).values_list("doctor_id", "scheduled_at"))
    blocked_dates = set(DoctorBlockedDate.objects.filter(
        doctor__in=doctors.values("pk"), date__gte=timezone.localdate()
    ).values_list("doctor_id", "date"))
    available_slots = []
    for slot in slot_rows:
        if (slot.doctor.user_id, slot.starts_at) in booked_at:
            continue
        if (slot.doctor_id, timezone.localtime(slot.starts_at).date()) in blocked_dates:
            continue
        slot.form_value = timezone.localtime(slot.starts_at).strftime("%Y-%m-%dT%H:%M")
        available_slots.append(slot)
    return render(request, "appointments/book_appointment.html", {
        "doctors": doctors,
        "departments": Department.objects.filter(
            doctors__verification_status=Doctor.VerificationStatus.APPROVED,
            doctors__user__is_active=True,
            doctors__user__role=User.Role.DOCTOR,
        ).distinct(),
        "selected_doctor": selected_doctor,
        "selected_department": str(selected_doctor_record.department_id) if selected_doctor_record else "",
        "selected_at": selected_at,
        "reason": reason,
        "initial_step": initial_step,
        "sidebar_template": "components/patient_sidebar.html",
        "page_key": "book_appointment",
        "minimum_datetime": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
        "available_slots": available_slots,
    })


@role_required(User.Role.PATIENT)
def patient_calendar(request):
    today = timezone.localdate()
    calendar_view = request.GET.get("view", "month")
    if calendar_view not in {"month", "week", "day"}:
        calendar_view = "month"
    focus_date = today
    requested_date = request.GET.get("date", "")
    if requested_date:
        try:
            focus_date = date.fromisoformat(requested_date)
        except ValueError:
            focus_date = today

    requested_month = request.GET.get("month", "")
    try:
        month_anchor = datetime.strptime(requested_month, "%Y-%m").date().replace(day=1) if requested_month else focus_date.replace(day=1)
    except ValueError:
        month_anchor = focus_date.replace(day=1)
    if requested_month and not requested_date:
        focus_date = month_anchor

    month_weeks = calendar.Calendar(firstweekday=6).monthdatescalendar(month_anchor.year, month_anchor.month)
    calendar_start = month_weeks[0][0]
    calendar_end = month_weeks[-1][-1]
    patient_appointments = Appointment.objects.filter(patient=request.user).select_related(
        "doctor", "doctor__doctor_profile__department"
    ).order_by("scheduled_at")

    appointments_by_date = {}
    all_events = []
    status_classes = {
        Appointment.Status.CONFIRMED: "bg-light-blue text-brand-blue border-brand-blue/40",
        Appointment.Status.PENDING: "bg-light-warning-container text-light-on-warning-container border-brand-warning/40",
        Appointment.Status.COMPLETED: "bg-light-success-container text-light-on-success-container border-brand-success/40",
        Appointment.Status.CANCELLED: "bg-light-error-container text-light-on-error-container border-light-error/40",
    }
    for appointment in patient_appointments:
        local_datetime = timezone.localtime(appointment.scheduled_at)
        try:
            department_name = appointment.doctor.doctor_profile.department.name
        except Doctor.DoesNotExist:
            department_name = ""
        event = {
            "appointment": appointment,
            "local_datetime": local_datetime,
            "day": local_datetime.date(),
            "doctor_name": appointment.doctor.get_full_name() or appointment.doctor.email,
            "department_name": department_name,
            "status_class": status_classes.get(appointment.status, "bg-light-surface-container-high"),
        }
        all_events.append(event)
        appointments_by_date.setdefault(event["day"], []).append(event)

    weeks = []
    for week in month_weeks:
        weeks.append([{
            "date": day,
            "in_month": day.month == month_anchor.month,
            "is_today": day == today,
            "events": appointments_by_date.get(day, []),
        } for day in week])

    week_start = focus_date - timedelta(days=(focus_date.weekday() + 1) % 7)
    week_end = week_start + timedelta(days=6)
    month_end = date(month_anchor.year, month_anchor.month, calendar.monthrange(month_anchor.year, month_anchor.month)[1])
    previous_month = (month_anchor.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    next_month = (month_end + timedelta(days=1)).strftime("%Y-%m")
    return render(request, "appointments/patient_calendar.html", {
        "sidebar_template": "components/patient_sidebar.html",
        "page_key": "calendar",
        "calendar_view": calendar_view,
        "weeks": weeks,
        "month_anchor": month_anchor,
        "month_label": month_anchor.strftime("%B %Y"),
        "previous_month": previous_month,
        "next_month": next_month,
        "today_month": today.strftime("%Y-%m"),
        "today_iso": today.isoformat(),
        "focus_date": focus_date,
        "focus_date_iso": focus_date.isoformat(),
        "focus_date_label": focus_date.strftime("%A, %d %B %Y"),
        "week_start": week_start,
        "week_end": week_end,
        "week_events": [event for event in all_events if week_start <= event["day"] <= week_end],
        "day_events": appointments_by_date.get(focus_date, []),
        "appointments": patient_appointments,
        "event_count": len(appointments_by_date.get(focus_date, [])),
    })


@role_required(User.Role.PATIENT)
def my_appointments(request):
    now = timezone.now()
    records = list(Appointment.objects.filter(patient=request.user).select_related(
        "doctor", "doctor__doctor_profile__department"
    ).order_by("-scheduled_at"))
    presented = []
    for appointment in records:
        try:
            doctor_profile = appointment.doctor.doctor_profile
            department_name = doctor_profile.department.name
            doctor_profile_id = doctor_profile.pk
        except Doctor.DoesNotExist:
            department_name = ""
            doctor_profile_id = None
        upcoming = appointment.status == Appointment.Status.CONFIRMED and appointment.scheduled_at >= now
        status_classes = {
            Appointment.Status.CONFIRMED: "bg-light-success-container text-light-on-success-container",
            Appointment.Status.PENDING: "bg-light-warning-container text-light-on-warning-container",
            Appointment.Status.COMPLETED: "bg-light-blue text-brand-blue",
            Appointment.Status.CANCELLED: "bg-light-error-container text-light-on-error-container",
        }
        presented.append({
            "appointment": appointment,
            "doctor_name": appointment.doctor.get_full_name() or appointment.doctor.email,
            "department_name": department_name,
            "doctor_profile_id": doctor_profile_id,
            "status_key": "upcoming" if upcoming else appointment.status.lower(),
            "status_class": status_classes.get(appointment.status, "bg-light-surface-container-low"),
            "can_cancel": upcoming or appointment.status == Appointment.Status.PENDING,
            "search_text": f"apt-{appointment.pk} {appointment.doctor.get_full_name()} {appointment.doctor.email} {department_name}".lower(),
        })

    return render(request, "appointments/my_appointments.html", {
        "sidebar_template": "components/patient_sidebar.html",
        "page_key": "my_appointments",
        "appointments": presented,
        "total_count": len(presented),
        "upcoming_count": sum(item["status_key"] == "upcoming" for item in presented),
        "pending_count": sum(item["appointment"].status == Appointment.Status.PENDING for item in presented),
        "completed_count": sum(item["appointment"].status == Appointment.Status.COMPLETED for item in presented),
        "cancelled_count": sum(item["appointment"].status == Appointment.Status.CANCELLED for item in presented),
        "departments": sorted({item["department_name"] for item in presented if item["department_name"]}),
    })


@role_required(User.Role.PATIENT)
@require_POST
def cancel_appointment(request, appointment_id):
    appointment = get_object_or_404(Appointment, pk=appointment_id, patient=request.user)
    cancellable = appointment.status == Appointment.Status.PENDING or (
        appointment.status == Appointment.Status.CONFIRMED and appointment.scheduled_at > timezone.now()
    )
    if cancellable:
        appointment.status = Appointment.Status.CANCELLED
        appointment.save(update_fields=["status"])
        DoctorNotification.objects.create(
            doctor=appointment.doctor,
            category=DoctorNotification.Category.APPOINTMENT,
            title="Appointment cancelled",
            body=f"{request.user.get_full_name() or request.user.email} cancelled the appointment scheduled for {timezone.localtime(appointment.scheduled_at):%d %b %Y at %I:%M %p}.",
            appointment=appointment,
        )
        messages.success(request, "Your appointment was cancelled.")
    else:
        messages.error(request, "This appointment can no longer be cancelled.")
    return redirect("appointments:list")


@role_required(User.Role.PATIENT)
def patient_dashboard(request):
    patient = Patient.objects.filter(user=request.user).first()
    now = timezone.now()
    appointments = Appointment.objects.filter(patient=request.user)
    upcoming = appointments.filter(
        scheduled_at__gte=now,
        status__in=(Appointment.Status.PENDING, Appointment.Status.CONFIRMED),
    ).select_related("doctor").order_by("scheduled_at")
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

    medical_records = MedicalRecord.objects.filter(patient=request.user).order_by("-recorded_at", "-pk")
    prescriptions = Prescription.objects.filter(patient=request.user).select_related("doctor").order_by("-prescribed_at", "-pk")

    return render(request, "appointments/patient_dashboard.html", {
        "sidebar_template": "components/patient_sidebar.html",
        "page_key": "dashboard",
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
        "recent_appointments": appointments.select_related("doctor").order_by("-scheduled_at")[:5],
        "monthly_appointments": monthly_appointments,
        "status_segments": status_segments,
        "chart_circumference": circumference,
        "dashboard_year": now.year,
        "medical_records": medical_records[:3],
        "medical_record_count": medical_records.count(),
        "recent_prescriptions": prescriptions[:3],
        "prescription_count": prescriptions.count(),
    })
