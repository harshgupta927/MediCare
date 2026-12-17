from pathlib import Path

from django import forms
from django.contrib import messages as django_messages
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import Doctor, Patient, User
from accounts.views import role_required
from core.models import record_audit_event
from .models import Conversation, DoctorNotification, MedicalRecord, Message, Notification, Prescription


class PatientProfilePhotoForm(forms.Form):
    profile_photo = forms.ImageField(required=False)
    clear_photo = forms.BooleanField(required=False)

    def clean_profile_photo(self):
        photo = self.cleaned_data.get("profile_photo")
        if photo and photo.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Choose an image smaller than 5 MB.")
        return photo


@role_required(User.Role.PATIENT)
def patient_messages(request):
    conversations = Conversation.objects.filter(patient=request.user).select_related("doctor").order_by("-updated_at")
    if request.method == "POST":
        body = request.POST.get("body", "").strip()
        conversation_id = request.POST.get("conversation_id", "").strip()
        if not body or len(body) > 4000:
            django_messages.error(request, "Enter a message of 1 to 4,000 characters.")
            return redirect("records:messages")

        if conversation_id.isdigit():
            conversation = get_object_or_404(conversations, pk=int(conversation_id))
        else:
            doctor_id = request.POST.get("doctor", "").strip()
            doctor_profile = None
            if doctor_id:
                doctor_profile = Doctor.objects.filter(
                    pk=doctor_id,
                    verification_status=Doctor.VerificationStatus.APPROVED,
                    user__role=User.Role.DOCTOR,
                    user__is_active=True,
                ).select_related("user", "department").first()
                if not doctor_profile:
                    django_messages.error(request, "Choose an approved doctor or the care desk.")
                    return redirect("records:messages")
            conversation = Conversation.objects.create(
                patient=request.user,
                doctor=doctor_profile.user if doctor_profile else None,
                subject=(f"Message for Dr. {doctor_profile.user.get_full_name()}" if doctor_profile else "Care support"),
            )

        Message.objects.create(conversation=conversation, sender=request.user, body=body)
        if conversation.doctor_id:
            DoctorNotification.objects.create(
                doctor=conversation.doctor,
                category=DoctorNotification.Category.MESSAGE,
                title="New patient message",
                body=f"{request.user.get_full_name() or request.user.email} sent you a message.",
                conversation=conversation,
            )
        conversation.updated_at = timezone.now()
        conversation.save(update_fields=["updated_at"])
        return redirect(f"/records/messages/?thread={conversation.pk}")

    thread_id = request.GET.get("thread", "")
    selected_conversation = None
    if thread_id.isdigit():
        selected_conversation = get_object_or_404(conversations, pk=int(thread_id))
    elif conversations.exists():
        selected_conversation = conversations.first()

    provider_info = "MediCare Care Desk"
    selected_doctor_profile = None
    messages_for_thread = []
    if selected_conversation:
        if selected_conversation.doctor:
            selected_doctor_profile = Doctor.objects.filter(user=selected_conversation.doctor).select_related("department").first()
            provider_info = selected_doctor_profile.department.name if selected_doctor_profile else "MediCare Care Team"
        incoming = selected_conversation.messages.filter(read_at__isnull=True).filter(
            Q(sender__isnull=True) | ~Q(sender=request.user)
        )
        if incoming.exists():
            incoming.update(read_at=timezone.now())
        messages_for_thread = selected_conversation.messages.select_related("sender").all()

    threads = list(conversations)
    for thread in threads:
        thread.last_message = thread.messages.order_by("-created_at", "-pk").first()
        thread.unread_count = thread.messages.filter(read_at__isnull=True).filter(
            Q(sender__isnull=True) | ~Q(sender=request.user)
        ).count()
        thread.contact = (thread.doctor.get_full_name() or thread.doctor.email) if thread.doctor else "MediCare Care Desk"

    doctors = Doctor.objects.filter(
        verification_status=Doctor.VerificationStatus.APPROVED,
        user__role=User.Role.DOCTOR,
        user__is_active=True,
    ).select_related("user", "department").order_by("user__last_name", "user__first_name")
    return render(request, "records/messages.html", {
        "sidebar_template": "components/patient_sidebar.html",
        "page_key": "messages",
        "threads": threads,
        "selected_conversation": selected_conversation,
        "selected_doctor_profile": selected_doctor_profile,
        "messages_for_thread": messages_for_thread,
        "provider_info": provider_info,
        "doctors": doctors,
        "unread_count": sum(thread.unread_count for thread in threads),
    })


@role_required(User.Role.PATIENT)
def notifications(request):
    notifications = Notification.objects.filter(patient=request.user).select_related(
        "appointment", "medical_record", "prescription", "conversation"
    )
    category = request.GET.get("category", "all").lower()
    if category == "unread":
        notifications = notifications.filter(read_at__isnull=True)
    elif category == "appointments":
        notifications = notifications.filter(category=Notification.Category.APPOINTMENT)
    elif category == "clinical":
        notifications = notifications.filter(category=Notification.Category.CLINICAL)
    else:
        category = "all"
    return render(request, "records/notifications.html", {
        "sidebar_template": "components/patient_sidebar.html",
        "page_key": "notifications",
        "notifications": notifications,
        "selected_category": category,
        "total_count": Notification.objects.filter(patient=request.user).count(),
        "unread_count": Notification.objects.filter(patient=request.user, read_at__isnull=True).count(),
    })


@role_required(User.Role.PATIENT)
def mark_all_notifications_read(request):
    if request.method != "POST":
        return redirect("records:notifications")
    Notification.objects.filter(patient=request.user, read_at__isnull=True).update(read_at=timezone.now())
    return redirect("records:notifications")


@role_required(User.Role.PATIENT)
def mark_notification_read(request, notification_id):
    if request.method != "POST":
        return redirect("records:notifications")
    notification = get_object_or_404(Notification, pk=notification_id, patient=request.user)
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return redirect("records:notifications")


@role_required(User.Role.PATIENT)
def index(request):
    records = MedicalRecord.objects.filter(patient=request.user).select_related("doctor").order_by("-recorded_at")
    profile = Patient.objects.filter(user=request.user).first()
    profile_photo_form = PatientProfilePhotoForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if not profile:
            django_messages.error(request, "Your patient profile is unavailable. Contact support to update it.")
        elif profile_photo_form.is_valid():
            photo = profile_photo_form.cleaned_data["profile_photo"]
            clear_photo = profile_photo_form.cleaned_data["clear_photo"]
            photo_updated = False
            if photo:
                old_photo_name = profile.profile_photo.name if profile.profile_photo else ""
                profile.profile_photo = photo
                profile.save(update_fields=["profile_photo"])
                if old_photo_name:
                    profile.profile_photo.storage.delete(old_photo_name)
                photo_updated = True
            elif clear_photo and profile.profile_photo:
                profile.profile_photo.delete(save=True)
                photo_updated = True
            else:
                django_messages.error(request, "Choose a photo to upload or select remove photo.")
            if photo_updated:
                record_audit_event(actor=request.user, action="PATIENT_PROFILE_PHOTO_UPDATED", target="Patient profile photo")
                django_messages.success(request, "Your profile photo was updated.")
                return redirect("/records/?tab=profile")
    category_counts = {
        category: records.filter(category=category).count()
        for category, _label in MedicalRecord.Category.choices
    }
    return render(request, "records/medical_records.html", {
        "sidebar_template": "components/patient_sidebar.html",
        "page_key": "medical_records",
        "records": records,
        "record_count": records.count(),
        "category_counts": category_counts,
        "profile": profile,
        "profile_tab": request.GET.get("tab") == "profile",
        "profile_photo_form": profile_photo_form,
    })


@role_required(User.Role.PATIENT)
def prescriptions(request):
    prescriptions = Prescription.objects.filter(patient=request.user).select_related("doctor").order_by("-prescribed_at")
    status = request.GET.get("status", "all").lower()
    query = request.GET.get("q", "").strip()
    if status == "active":
        prescriptions = prescriptions.filter(status=Prescription.Status.ACTIVE)
    elif status == "completed":
        prescriptions = prescriptions.filter(status=Prescription.Status.COMPLETED)
    else:
        status = "all"
    if query:
        prescriptions = prescriptions.filter(
            Q(diagnosis__icontains=query)
            | Q(medication_details__icontains=query)
            | Q(doctor__first_name__icontains=query)
            | Q(doctor__last_name__icontains=query)
        )

    return render(request, "records/prescriptions.html", {
        "sidebar_template": "components/patient_sidebar.html",
        "page_key": "prescriptions",
        "prescriptions": prescriptions,
        "prescription_count": prescriptions.count(),
        "active_count": Prescription.objects.filter(patient=request.user, status=Prescription.Status.ACTIVE).count(),
        "completed_count": Prescription.objects.filter(patient=request.user, status=Prescription.Status.COMPLETED).count(),
        "selected_status": status,
        "query": query,
    })


@role_required(User.Role.PATIENT)
def document(request, record_id):
    record = get_object_or_404(MedicalRecord, pk=record_id, patient=request.user)
    if not record.document:
        raise Http404("This record has no attached document.")
    try:
        file_handle = record.document.open("rb")
    except (OSError, ValueError):
        raise Http404("The document is unavailable.")
    return FileResponse(file_handle, as_attachment=True, filename=Path(record.document.name).name)
