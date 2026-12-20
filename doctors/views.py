import calendar
from datetime import date, datetime, time, timedelta

from django import forms
from django.contrib import messages
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.db.models import Q
from django.views.decorators.http import require_http_methods
from django.db.models import Count
from django.db.models.functions import ExtractMonth

from appointments.models import Appointment, DoctorAvailability, DoctorBlockedDate
from accounts.models import Department, Doctor, Patient, User
from accounts.views import role_required
from core.models import record_audit_event
from records.models import (
    Consultation,
    Conversation,
    DoctorNotification,
    MedicalRecord,
    Message,
    Notification,
    Prescription,
)


class DoctorProfilePhotoForm(forms.Form):
    profile_photo = forms.ImageField(required=False)
    clear_photo = forms.BooleanField(required=False)

    def clean_profile_photo(self):
        photo = self.cleaned_data.get("profile_photo")
        if photo and photo.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Choose an image smaller than 5 MB.")
        return photo


def _doctor_profile_page_context(request, doctor, form):
    display_name = request.user.get_full_name() or request.user.email
    return {
        "doctor": doctor,
        "form": form,
        "sidebar_template": "components/doctor_sidebar.html",
        "doctor_display_name": display_name,
        "doctor_initials": "".join(part[0].upper() for part in display_name.split()[:2]),
        "doctor_department": doctor.department.name,
        "pending_count": Appointment.objects.filter(
            doctor=request.user, status=Appointment.Status.PENDING
        ).count(),
        "pending_approval": doctor.verification_status != Doctor.VerificationStatus.APPROVED,
    }


@role_required(User.Role.DOCTOR)
@require_http_methods(["GET", "POST"])
def doctor_profile(request):
    doctor = get_object_or_404(Doctor.objects.select_related("user", "department"), user=request.user)
    form = DoctorProfilePhotoForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        photo = form.cleaned_data["profile_photo"]
        clear_photo = form.cleaned_data["clear_photo"]
        if photo:
            old_photo_name = doctor.profile_photo.name if doctor.profile_photo else ""
            doctor.profile_photo = photo
            doctor.save(update_fields=["profile_photo"])
            if old_photo_name:
                doctor.profile_photo.storage.delete(old_photo_name)
        elif clear_photo and doctor.profile_photo:
            doctor.profile_photo.delete(save=True)
        else:
            messages.error(request, "Choose a photo to upload or select remove photo.")
            return render(request, "doctors/doctor_profile.html", _doctor_profile_page_context(request, doctor, form))
        record_audit_event(actor=request.user, action="DOCTOR_PROFILE_PHOTO_UPDATED", target="Doctor profile photo")
        messages.success(request, "Your profile photo was updated.")
        return redirect("doctors:profile")
    return render(request, "doctors/doctor_profile.html", _doctor_profile_page_context(request, doctor, form))


@role_required(User.Role.DOCTOR)
def doctor_dashboard(request):
    doctor = Doctor.objects.filter(user=request.user).select_related("department").first()
    appointments = Appointment.objects.filter(doctor=request.user).select_related("patient")
    today = timezone.localdate()
    today_appointments = appointments.filter(scheduled_at__date=today).exclude(
        status=Appointment.Status.CANCELLED
    )
    completed_count = appointments.filter(status=Appointment.Status.COMPLETED).count()
    confirmed_count = appointments.filter(status=Appointment.Status.CONFIRMED).count()
    pending_count = appointments.filter(status=Appointment.Status.PENDING).count()
    cancelled_count = appointments.filter(status=Appointment.Status.CANCELLED).count()
    month_counts = {
        row["month"]: row["total"]
        for row in appointments.filter(
            status=Appointment.Status.COMPLETED, scheduled_at__year=today.year
        ).annotate(month=ExtractMonth("scheduled_at")).values("month").annotate(total=Count("id"))
    }
    monthly_counts = [month_counts.get(month, 0) for month in range(1, 13)]
    max_monthly_count = max(monthly_counts, default=0)
    chart_months = []
    for month, label in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1):
        count = month_counts.get(month, 0)
        chart_months.append({
            "label": label,
            "count": count,
            "height": round(count * 100 / max_monthly_count) if max_monthly_count else 0,
        })
    all_status_count = completed_count + confirmed_count + pending_count + cancelled_count
    completed_percent = round(completed_count * 100 / all_status_count) if all_status_count else 0
    confirmed_percent = round(confirmed_count * 100 / all_status_count) if all_status_count else 0
    pending_percent = round(pending_count * 100 / all_status_count) if all_status_count else 0
    confirmed_end = completed_percent + confirmed_percent
    pending_end = confirmed_end + pending_percent
    return render(request, "doctors/doctor_dashboard.html", {
        "doctor": doctor,
        "pending_approval": not doctor or doctor.verification_status != Doctor.VerificationStatus.APPROVED,
        "sidebar_template": "components/doctor_sidebar.html",
        "today_appointments": today_appointments,
        "today_visits_count": today_appointments.count(),
        "total_patients_count": appointments.values("patient_id").distinct().count(),
        "upcoming_count": appointments.filter(
            scheduled_at__gte=timezone.now(), status=Appointment.Status.CONFIRMED
        ).count(),
        "completed_count": completed_count,
        "pending_count": pending_count,
        "confirmed_count": confirmed_count,
        "cancelled_count": cancelled_count,
        "chart_months": chart_months,
        "chart_year": today.year,
        "dashboard_date": today,
        "avg_monthly_count": round(sum(monthly_counts) / 12),
        "completed_percent": completed_percent,
        "confirmed_end": confirmed_end,
        "pending_end": pending_end,
        "doctor_display_name": request.user.get_full_name() or request.user.email,
        "doctor_initials": "".join(part[0].upper() for part in (request.user.get_full_name() or request.user.email).split()[:2]),
        "doctor_department": doctor.department.name if doctor else "Doctor",
    })


@role_required(User.Role.PATIENT)
def find_doctors(request):
    doctors = Doctor.objects.filter(
        verification_status=Doctor.VerificationStatus.APPROVED,
        user__is_active=True,
        user__role=User.Role.DOCTOR,
    ).select_related("user", "department").order_by("user__last_name", "user__first_name")

    query = request.GET.get("q", "").strip()
    department_id = request.GET.get("department", "").strip()
    if query:
        doctors = doctors.filter(
            Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(department__name__icontains=query)
            | Q(qualification__icontains=query)
        )
    if department_id.isdigit():
        doctors = doctors.filter(department_id=int(department_id))
    elif department_id:
        doctors = doctors.filter(department__name__iexact=department_id)

    return render(request, "doctors/find_doctors.html", {
        "doctors": doctors,
        "departments": Department.objects.filter(doctors__verification_status=Doctor.VerificationStatus.APPROVED).distinct(),
        "query": query,
        "selected_department": department_id,
        "doctor_count": doctors.count(),
        "sidebar_template": "components/patient_sidebar.html",
        "page_key": "find_doctors",
    })


@role_required(User.Role.DOCTOR)
def doctor_availability(request):
    doctor = Doctor.objects.filter(user=request.user).first()
    if not doctor:
        messages.error(request, "Your doctor profile could not be found.")
        return redirect("doctors:dashboard")

    today = timezone.localdate()
    selected_month = request.GET.get("month", "")
    try:
        month_start = datetime.strptime(selected_month, "%Y-%m").date().replace(day=1) if selected_month else today.replace(day=1)
    except ValueError:
        month_start = today.replace(day=1)
    month_end = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
    if request.method == "POST":
        if doctor.verification_status != Doctor.VerificationStatus.APPROVED:
            messages.error(request, "Availability can be changed after your credentials are approved.")
            return redirect("doctors:availability")
        action = request.POST.get("action", "generate")
        try:
            selected_date = date.fromisoformat(request.POST.get("date", ""))
        except ValueError:
            messages.error(request, "Choose a valid date.")
            return redirect("doctors:availability")

        if action == "block":
            DoctorBlockedDate.objects.get_or_create(doctor=doctor, date=selected_date)
            messages.success(request, f"{selected_date:%d %b %Y} is now blocked for new appointments.")
            return redirect(f"/doctors/availability/?month={selected_date:%Y-%m}")

        try:
            start_time = time.fromisoformat(request.POST.get("start_time", ""))
            end_time = time.fromisoformat(request.POST.get("end_time", ""))
            duration = int(request.POST.get("duration", "30"))
        except (TypeError, ValueError):
            messages.error(request, "Enter a valid start time, end time, and slot duration.")
            return redirect("doctors:availability")
        if duration not in {15, 20, 30} or end_time <= start_time:
            messages.error(request, "Choose a supported duration and an end time after the start time.")
            return redirect("doctors:availability")
        if selected_date < today or selected_date > today + timedelta(days=90):
            messages.error(request, "Availability can be created for today through the next 90 days.")
            return redirect("doctors:availability")

        dates = [selected_date]
        if request.POST.get("repeat_weekly") == "on":
            repeat_day_count = min(29, (today + timedelta(days=90) - selected_date).days + 1)
            dates = [selected_date + timedelta(days=offset) for offset in range(repeat_day_count)
                     if (selected_date + timedelta(days=offset)).weekday() < 5]
        blocked = set(DoctorBlockedDate.objects.filter(doctor=doctor, date__in=dates).values_list("date", flat=True))
        slot_duration = timedelta(minutes=duration)
        generated = 0
        skipped = 0
        with transaction.atomic():
            for slot_date in dates:
                if slot_date in blocked:
                    continue
                slot_start = datetime.combine(slot_date, start_time)
                slot_end_limit = datetime.combine(slot_date, end_time)
                while slot_start + slot_duration <= slot_end_limit:
                    aware_start = timezone.make_aware(slot_start, timezone.get_current_timezone())
                    aware_end = timezone.make_aware(slot_start + slot_duration, timezone.get_current_timezone())
                    if aware_start <= timezone.now():
                        skipped += 1
                    elif Appointment.objects.filter(doctor=request.user, scheduled_at=aware_start).exclude(
                        status=Appointment.Status.CANCELLED
                    ).exists():
                        skipped += 1
                    else:
                        _, created = DoctorAvailability.objects.get_or_create(
                            doctor=doctor, starts_at=aware_start, defaults={"ends_at": aware_end}
                        )
                        generated += int(created)
                        skipped += int(not created)
                    slot_start += slot_duration
        if generated:
            messages.success(request, f"Created {generated} appointment slot(s). {skipped} existing or past slot(s) were skipped.")
        else:
            messages.info(request, "No new slots were created. The selected times may already exist, be blocked, or be in the past.")
        return redirect(f"/doctors/availability/?month={selected_date:%Y-%m}")

    slots = DoctorAvailability.objects.filter(
        doctor=doctor,
        starts_at__date__gte=month_start,
        starts_at__date__lt=month_end,
    ).order_by("starts_at")
    appointments = {
        item.scheduled_at: item
        for item in Appointment.objects.filter(doctor=request.user, scheduled_at__date__gte=month_start,
                                               scheduled_at__date__lt=month_end).exclude(
                                                   status=Appointment.Status.CANCELLED
                                               )
    }
    slots_by_date = {}
    for slot in slots:
        local_start = timezone.localtime(slot.starts_at)
        appointment = appointments.get(slot.starts_at)
        slots_by_date.setdefault(local_start.date(), []).append({
            "slot": slot,
            "appointment": appointment,
            "is_open": appointment is None,
            "is_past": slot.starts_at <= timezone.now(),
        })
    blocked_dates = set(DoctorBlockedDate.objects.filter(
        doctor=doctor, date__gte=month_start, date__lt=month_end
    ).values_list("date", flat=True))
    month_weeks = calendar.Calendar(firstweekday=6).monthdatescalendar(month_start.year, month_start.month)
    weeks = [[{
        "date": day,
        "in_month": day.month == month_start.month,
        "is_today": day == today,
        "is_blocked": day in blocked_dates,
        "slots": slots_by_date.get(day, []),
    } for day in week] for week in month_weeks]
    previous_month = (month_start - timedelta(days=1)).strftime("%Y-%m")
    next_month = month_end.strftime("%Y-%m")
    return render(request, "doctors/doctor_availability.html", {
        "doctor": doctor,
        "sidebar_template": "components/doctor_sidebar.html",
        "doctor_display_name": request.user.get_full_name() or request.user.email,
        "doctor_initials": "".join(part[0].upper() for part in (request.user.get_full_name() or request.user.email).split()[:2]),
        "doctor_department": doctor.department.name,
        "now": timezone.now(),
        "pending_count": Appointment.objects.filter(doctor=request.user, status=Appointment.Status.PENDING).count(),
        "pending_approval": doctor.verification_status != Doctor.VerificationStatus.APPROVED,
        "weeks": weeks,
        "slots_by_date": slots_by_date,
        "month_start": month_start,
        "month_label": month_start.strftime("%B %Y"),
        "previous_month": previous_month,
        "next_month": next_month,
        "minimum_date": today.isoformat(),
        "repeat_default": True,
    })


@role_required(User.Role.DOCTOR)
def doctor_appointments(request):
    records = Appointment.objects.filter(doctor=request.user).select_related("patient").order_by("scheduled_at")
    status_filter = request.GET.get("status", "ALL").upper()
    valid_filters = {choice for choice, _ in Appointment.Status.choices}
    if status_filter not in valid_filters | {"ALL"}:
        status_filter = "ALL"
    pending_count = records.filter(status=Appointment.Status.PENDING).count()
    if status_filter != "ALL":
        records = records.filter(status=status_filter)
    return render(request, "doctors/doctor_appointments.html", {
        "appointments": records,
        "status_filter": status_filter,
        "status_choices": Appointment.Status.choices,
        "pending_count": pending_count,
        "appointment_count": records.count(),
        "sidebar_template": "components/doctor_sidebar.html",
        "doctor_display_name": request.user.get_full_name() or request.user.email,
        "doctor_initials": "".join(part[0].upper() for part in (request.user.get_full_name() or request.user.email).split()[:2]),
        "doctor_department": request.user.doctor_profile.department.name if hasattr(request.user, "doctor_profile") else "Doctor",
    })


@role_required(User.Role.DOCTOR)
def doctor_calendar(request):
    doctor = Doctor.objects.filter(user=request.user).select_related("department").first()
    if not doctor:
        messages.error(request, "Your doctor profile could not be found.")
        return redirect("doctors:dashboard")

    today = timezone.localdate()
    view = request.GET.get("view", "month").lower()
    if view not in {"month", "week", "day"}:
        view = "month"
    try:
        focus_date = date.fromisoformat(request.GET.get("date", "")) if request.GET.get("date") else today
    except ValueError:
        focus_date = today
    try:
        month_start = datetime.strptime(request.GET.get("month", ""), "%Y-%m").date().replace(day=1)
    except ValueError:
        month_start = focus_date.replace(day=1)
    if view == "month" and request.GET.get("month") and not request.GET.get("date"):
        focus_date = month_start

    previous_month = ""
    next_month = ""
    if view == "month":
        month_end = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        first_day = month_start - timedelta(days=month_start.weekday())
        last_day = month_end - timedelta(days=1)
        last_day += timedelta(days=(6 - last_day.weekday()) % 7)
        dates = [first_day + timedelta(days=offset) for offset in range((last_day - first_day).days + 1)]
        previous_date = (month_start - timedelta(days=1)).replace(day=1)
        next_date = month_end
        previous_month = previous_date.strftime("%Y-%m")
        next_month = next_date.strftime("%Y-%m")
        title = month_start.strftime("%B %Y")
    elif view == "week":
        first_day = focus_date - timedelta(days=focus_date.weekday())
        dates = [first_day + timedelta(days=offset) for offset in range(7)]
        previous_date = focus_date - timedelta(days=7)
        next_date = focus_date + timedelta(days=7)
        title = f"{dates[0]:%d %b} – {dates[-1]:%d %b %Y}"
    else:
        first_day = focus_date
        dates = [focus_date]
        previous_date = focus_date - timedelta(days=1)
        next_date = focus_date + timedelta(days=1)
        title = focus_date.strftime("%A, %d %B %Y")

    after_last_day = dates[-1] + timedelta(days=1)
    appointments = Appointment.objects.filter(
        doctor=request.user,
        scheduled_at__date__gte=dates[0],
        scheduled_at__date__lt=after_last_day,
    ).select_related("patient").order_by("scheduled_at")
    appointments_by_day = {}
    for appointment in appointments:
        local_start = timezone.localtime(appointment.scheduled_at)
        appointments_by_day.setdefault(local_start.date(), []).append(appointment)

    slots = DoctorAvailability.objects.filter(
        doctor=doctor,
        starts_at__date__gte=dates[0],
        starts_at__date__lt=after_last_day,
    ).order_by("starts_at")
    slots_by_day = {}
    for slot in slots:
        local_start = timezone.localtime(slot.starts_at)
        slots_by_day.setdefault(local_start.date(), []).append(slot)

    blocked_dates = set(DoctorBlockedDate.objects.filter(
        doctor=doctor, date__gte=dates[0], date__lt=after_last_day
    ).values_list("date", flat=True))
    calendar_days = []
    for day in dates:
        day_appointments = appointments_by_day.get(day, [])
        day_slots = slots_by_day.get(day, [])
        active_times = {
            appointment.scheduled_at for appointment in day_appointments
            if appointment.status != Appointment.Status.CANCELLED
        }
        open_slots = [slot for slot in day_slots
                      if slot.starts_at not in active_times and slot.starts_at > timezone.now()]
        calendar_days.append({
            "date": day,
            "in_month": day.month == month_start.month,
            "is_today": day == today,
            "is_blocked": day in blocked_dates,
            "weekly_off": day.weekday() == 6,
            "appointments": day_appointments,
            "slots": day_slots,
            "open_slots": open_slots,
        })
    weeks = [calendar_days[index:index + 7] for index in range(0, len(calendar_days), 7)] if view == "month" else []
    return render(request, "doctors/doctor_calendar.html", {
        "doctor": doctor,
        "sidebar_template": "components/doctor_sidebar.html",
        "doctor_display_name": request.user.get_full_name() or request.user.email,
        "doctor_initials": "".join(part[0].upper() for part in (request.user.get_full_name() or request.user.email).split()[:2]),
        "doctor_department": doctor.department.name,
        "pending_count": Appointment.objects.filter(doctor=request.user, status=Appointment.Status.PENDING).count(),
        "pending_approval": doctor.verification_status != Doctor.VerificationStatus.APPROVED,
        "calendar_view": view,
        "calendar_title": title,
        "calendar_days": calendar_days,
        "weeks": weeks,
        "month_start": month_start,
        "focus_date": focus_date,
        "previous_date": previous_date.isoformat(),
        "next_date": next_date.isoformat(),
        "previous_month": previous_month if view == "month" else "",
        "next_month": next_month if view == "month" else "",
        "focus_month": focus_date.strftime("%Y-%m"),
        "today_date": today.isoformat(),
    })


@role_required(User.Role.DOCTOR)
@require_http_methods(["POST"])
def update_appointment(request, appointment_id, action):
    appointment = get_object_or_404(Appointment, pk=appointment_id, doctor=request.user)
    transitions = {
        "confirm": (Appointment.Status.PENDING, Appointment.Status.CONFIRMED),
        "complete": (Appointment.Status.CONFIRMED, Appointment.Status.COMPLETED),
        "no-show": (Appointment.Status.CONFIRMED, Appointment.Status.NO_SHOW),
        "cancel": ((Appointment.Status.PENDING, Appointment.Status.CONFIRMED), Appointment.Status.CANCELLED),
    }
    transition = transitions.get(action)
    if not transition:
        messages.error(request, "That appointment action is not available.")
        return redirect("doctors:appointments")
    allowed_from, next_status = transition
    if appointment.status not in (allowed_from if isinstance(allowed_from, tuple) else (allowed_from,)):
        messages.error(request, "The appointment status changed or that action is no longer available.")
        return redirect("doctors:appointments")
    appointment.status = next_status
    appointment.save(update_fields=["status"])
    Notification.objects.create(
        patient=appointment.patient,
        category=Notification.Category.APPOINTMENT,
        title=f"Appointment {next_status.lower().replace('_', ' ')}",
        body=f"Your appointment with Dr. {request.user.get_full_name() or request.user.email} on {timezone.localtime(appointment.scheduled_at):%d %b %Y at %I:%M %p} is now {next_status.lower().replace('_', ' ')}.",
        appointment=appointment,
    )
    messages.success(request, "Appointment updated.")
    return redirect("doctors:appointments")


@role_required(User.Role.DOCTOR)
@require_http_methods(["GET", "POST"])
def doctor_consultation(request):
    eligible_appointments = Appointment.objects.filter(
        doctor=request.user,
        status__in=(Appointment.Status.CONFIRMED, Appointment.Status.COMPLETED),
    ).select_related("patient").order_by("scheduled_at")
    appointment_id = request.POST.get("appointment_id") if request.method == "POST" else request.GET.get("appointment")
    appointment = eligible_appointments.filter(pk=appointment_id).first() if appointment_id and appointment_id.isdigit() else None
    if not appointment:
        appointment = eligible_appointments.filter(status=Appointment.Status.CONFIRMED).first()

    consultation = Consultation.objects.filter(appointment=appointment).first() if appointment else None
    prescription = getattr(consultation, "prescription", None) if consultation else None
    diagnosis = request.POST.get("diagnosis", consultation.diagnosis if consultation else "")
    notes = request.POST.get("notes", consultation.notes if consultation else "")
    advice = request.POST.get("follow_up_advice", consultation.follow_up_advice if consultation else "")
    if request.method == "POST":
        if not appointment:
            messages.error(request, "Choose one of your confirmed appointments before starting a consultation.")
        else:
            names = request.POST.getlist("medicine_name")
            dosages = request.POST.getlist("dosage")
            frequencies = request.POST.getlist("frequency")
            durations = request.POST.getlist("duration")
            row_count = max(map(len, (names, dosages, frequencies, durations)), default=0)
            medicines = []
            invalid_row = False
            for index in range(row_count):
                row = {
                    "name": names[index].strip() if index < len(names) else "",
                    "dosage": dosages[index].strip() if index < len(dosages) else "",
                    "frequency": frequencies[index].strip() if index < len(frequencies) else "",
                    "duration": durations[index].strip() if index < len(durations) else "",
                }
                if not any(row.values()):
                    continue
                if not all(row.values()):
                    invalid_row = True
                    break
                medicines.append(row)

            if not diagnosis.strip():
                messages.error(request, "Enter a primary diagnosis.")
            elif invalid_row:
                messages.error(request, "Complete all four fields for each medicine, or remove the empty row.")
            elif not medicines:
                messages.error(request, "Add at least one medicine to generate the e-prescription.")
            else:
                now = timezone.now()
                medication_details = "\n\n".join(
                    f"Medicine: {item['name']}\nDosage: {item['dosage']}\nFrequency: {item['frequency']}\nDuration: {item['duration']}"
                    for item in medicines
                )
                with transaction.atomic():
                    consultation, _ = Consultation.objects.update_or_create(
                        appointment=appointment,
                        defaults={
                            "doctor": request.user,
                            "patient": appointment.patient,
                            "diagnosis": diagnosis.strip(),
                            "notes": notes.strip(),
                            "follow_up_advice": advice.strip(),
                            "occurred_at": now,
                        },
                    )
                    prescription, prescription_created = Prescription.objects.update_or_create(
                        consultation=consultation,
                        defaults={
                            "patient": appointment.patient,
                            "doctor": request.user,
                            "appointment": appointment,
                            "diagnosis": diagnosis.strip(),
                            "medication_details": medication_details,
                            "medications": medicines,
                            "status": Prescription.Status.ACTIVE,
                            "prescribed_at": now,
                        },
                    )
                    if appointment.status != Appointment.Status.COMPLETED:
                        appointment.status = Appointment.Status.COMPLETED
                        appointment.save(update_fields=["status"])
                    if prescription_created:
                        record_audit_event(
                            actor=request.user,
                            action="PRESCRIPTION_CREATED",
                            target=f"Prescription #{prescription.pk}",
                        )
                        Notification.objects.create(
                            patient=appointment.patient,
                            category=Notification.Category.CLINICAL,
                            title="A new prescription is available",
                            body=f"Dr. {request.user.get_full_name() or request.user.email} issued a prescription for {diagnosis.strip()}.",
                            appointment=appointment,
                            prescription=prescription,
                        )
                messages.success(request, "Consultation and e-prescription saved.")
                return redirect("doctors:prescriptions")

    patient_profile = None
    patient_age = None
    patient_records = []
    if appointment:
        patient_profile = Patient.objects.filter(user=appointment.patient).first()
        if patient_profile:
            today = timezone.localdate()
            dob = patient_profile.date_of_birth
            patient_age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        patient_records = MedicalRecord.objects.filter(patient=appointment.patient).order_by("-recorded_at")[:5]

    if request.method == "POST":
        medicine_rows = []
        for index, name in enumerate(request.POST.getlist("medicine_name")):
            medicine_rows.append({
                "name": name,
                "dosage": request.POST.getlist("dosage")[index] if index < len(request.POST.getlist("dosage")) else "",
                "frequency": request.POST.getlist("frequency")[index] if index < len(request.POST.getlist("frequency")) else "",
                "duration": request.POST.getlist("duration")[index] if index < len(request.POST.getlist("duration")) else "",
            })
    else:
        medicine_rows = prescription.medications if prescription and prescription.medications else [{"name": "", "dosage": "", "frequency": "", "duration": ""}]

    display_name = request.user.get_full_name() or request.user.email
    doctor = Doctor.objects.filter(user=request.user).select_related("department").first()
    return render(request, "doctors/doctor_consultation.html", {
        "appointments": eligible_appointments,
        "appointment": appointment,
        "consultation": consultation,
        "prescription": prescription,
        "diagnosis": diagnosis,
        "notes": notes,
        "follow_up_advice": advice,
        "medicine_rows": medicine_rows,
        "patient_profile": patient_profile,
        "patient_age": patient_age,
        "patient_records": patient_records,
        "sidebar_template": "components/doctor_sidebar.html",
        "doctor_display_name": display_name,
        "doctor_initials": "".join(part[0].upper() for part in display_name.split()[:2]),
        "doctor_department": doctor.department.name if doctor else "Doctor",
        "pending_count": Appointment.objects.filter(doctor=request.user, status=Appointment.Status.PENDING).count(),
        "pending_approval": not doctor or doctor.verification_status != Doctor.VerificationStatus.APPROVED,
    })


@role_required(User.Role.DOCTOR)
def doctor_prescriptions(request):
    prescriptions = Prescription.objects.filter(doctor=request.user).select_related(
        "patient", "appointment", "consultation"
    ).order_by("-prescribed_at")
    query = request.GET.get("q", "").strip()
    if query:
        prescriptions = prescriptions.filter(
            Q(diagnosis__icontains=query)
            | Q(medication_details__icontains=query)
            | Q(patient__first_name__icontains=query)
            | Q(patient__last_name__icontains=query)
            | Q(patient__email__icontains=query)
        )
    selected_id = request.GET.get("prescription", "")
    selected = prescriptions.filter(pk=selected_id).first() if selected_id.isdigit() else prescriptions.first()
    doctor = Doctor.objects.filter(user=request.user).select_related("department").first()
    display_name = request.user.get_full_name() or request.user.email
    return render(request, "doctors/doctor_prescriptions.html", {
        "prescriptions": prescriptions,
        "selected_prescription": selected,
        "doctor": doctor,
        "query": query,
        "sidebar_template": "components/doctor_sidebar.html",
        "doctor_display_name": display_name,
        "doctor_initials": "".join(part[0].upper() for part in display_name.split()[:2]),
        "doctor_department": doctor.department.name if doctor else "Doctor",
        "pending_count": Appointment.objects.filter(doctor=request.user, status=Appointment.Status.PENDING).count(),
        "pending_approval": not doctor or doctor.verification_status != Doctor.VerificationStatus.APPROVED,
    })


@role_required(User.Role.DOCTOR)
@require_http_methods(["GET", "POST"])
def doctor_messages(request):
    conversations = Conversation.objects.filter(doctor=request.user).select_related("patient").order_by("-updated_at")
    if request.method == "POST":
        conversation_id = request.POST.get("conversation_id", "").strip()
        body = request.POST.get("body", "").strip()
        if not conversation_id.isdigit():
            messages.error(request, "Choose a patient conversation first.")
            return redirect("doctors:messages")
        conversation = get_object_or_404(conversations, pk=int(conversation_id))
        if not body or len(body) > 4000:
            messages.error(request, "Enter a message of 1 to 4,000 characters.")
            return redirect(f"/doctors/messages/?thread={conversation.pk}")
        Message.objects.create(conversation=conversation, sender=request.user, body=body)
        Notification.objects.create(
            patient=conversation.patient,
            category=Notification.Category.MESSAGE,
            title="New message from your doctor",
            body=f"Dr. {request.user.get_full_name() or request.user.email} sent you a message.",
            conversation=conversation,
        )
        conversation.updated_at = timezone.now()
        conversation.save(update_fields=["updated_at"])
        return redirect(f"/doctors/messages/?thread={conversation.pk}")

    thread_id = request.GET.get("thread", "")
    selected = get_object_or_404(conversations, pk=int(thread_id)) if thread_id.isdigit() else conversations.first()
    if selected:
        Message.objects.filter(conversation_id=selected.pk, read_at__isnull=True).exclude(
            sender_id=request.user.pk
        ).update(read_at=timezone.now())
        messages_for_thread = Message.objects.filter(conversation_id=selected.pk).select_related("sender")
    else:
        messages_for_thread = []
    threads = []
    for conversation in conversations:
        message_query = Message.objects.filter(conversation_id=conversation.pk)
        threads.append({
            "conversation": conversation,
            "last_message": message_query.order_by("-created_at", "-pk").first(),
            "unread_count": message_query.filter(read_at__isnull=True).exclude(sender_id=request.user.pk).count(),
            "contact": conversation.patient.get_full_name() or conversation.patient.email,
        })
    doctor = Doctor.objects.filter(user=request.user).select_related("department").first()
    display_name = request.user.get_full_name() or request.user.email
    return render(request, "doctors/doctor_messages.html", {
        "threads": threads,
        "selected_conversation": selected,
        "messages_for_thread": messages_for_thread,
        "unread_count": sum(thread["unread_count"] for thread in threads),
        "sidebar_template": "components/doctor_sidebar.html",
        "doctor_display_name": display_name,
        "doctor_initials": "".join(part[0].upper() for part in display_name.split()[:2]),
        "doctor_department": doctor.department.name if doctor else "Doctor",
        "pending_count": Appointment.objects.filter(doctor=request.user, status=Appointment.Status.PENDING).count(),
        "pending_approval": not doctor or doctor.verification_status != Doctor.VerificationStatus.APPROVED,
    })


@role_required(User.Role.DOCTOR)
def doctor_notifications(request):
    notifications = DoctorNotification.objects.filter(doctor=request.user).select_related(
        "appointment", "conversation", "conversation__patient"
    )
    category = request.GET.get("category", "all").lower()
    if category == "unread":
        notifications = notifications.filter(read_at__isnull=True)
    elif category in {"appointments", "messages", "clinical"}:
        category_code = {
            "appointments": DoctorNotification.Category.APPOINTMENT,
            "messages": DoctorNotification.Category.MESSAGE,
            "clinical": DoctorNotification.Category.CLINICAL,
        }[category]
        notifications = notifications.filter(category=category_code)
    else:
        category = "all"
    doctor = Doctor.objects.filter(user=request.user).select_related("department").first()
    display_name = request.user.get_full_name() or request.user.email
    return render(request, "doctors/doctor_notifications.html", {
        "notifications": notifications,
        "selected_category": category,
        "total_count": DoctorNotification.objects.filter(doctor=request.user).count(),
        "unread_count": DoctorNotification.objects.filter(doctor=request.user, read_at__isnull=True).count(),
        "sidebar_template": "components/doctor_sidebar.html",
        "doctor_display_name": display_name,
        "doctor_initials": "".join(part[0].upper() for part in display_name.split()[:2]),
        "doctor_department": doctor.department.name if doctor else "Doctor",
        "pending_count": Appointment.objects.filter(doctor=request.user, status=Appointment.Status.PENDING).count(),
        "pending_approval": not doctor or doctor.verification_status != Doctor.VerificationStatus.APPROVED,
    })


@role_required(User.Role.DOCTOR)
@require_http_methods(["POST"])
def mark_all_doctor_notifications_read(request):
    DoctorNotification.objects.filter(doctor=request.user, read_at__isnull=True).update(read_at=timezone.now())
    return redirect("doctors:notifications")


@role_required(User.Role.DOCTOR)
@require_http_methods(["POST"])
def mark_doctor_notification_read(request, notification_id):
    notification = get_object_or_404(DoctorNotification, pk=notification_id, doctor=request.user)
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return redirect("doctors:notifications")


