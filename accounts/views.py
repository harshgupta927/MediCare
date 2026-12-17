from functools import wraps
import logging
import re
import uuid

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from core.models import AuditLog, record_audit_event
from .models import Department, Doctor, Patient, User

logger = logging.getLogger(__name__)


def username_for_email(email):
    """Choose an independent, nearly collision-proof username for email sign-in."""
    base = re.sub(r"[^\w.@+-]", "_", email, flags=re.UNICODE)[:140].strip("._+-") or "member"
    username = f"{base[:130]}_{uuid.uuid4().hex[:12]}"
    while User.objects.filter(username__iexact=username).exists():
        username = f"{base[:130]}_{uuid.uuid4().hex[:12]}"
    return username


def integrity_error_message(email, error, license_number=None, phone=None):
    """Report duplicate email only when it is actually the conflicting field."""
    if User.objects.filter(email__iexact=email).exists():
        return "An account already exists for that email address. Sign in or use a different email."
    if license_number and Doctor.objects.filter(license_number__iexact=license_number).exists():
        return "That medical license number is already registered. Check it or contact support if this is unexpected."
    if phone and Patient.objects.filter(phone=phone).exists():
        return "A patient profile already uses that phone number. Check it or contact support if this is unexpected."

    cause = getattr(error, "__cause__", None)
    diagnostic = getattr(cause, "diag", None)
    constraint = getattr(diagnostic, "constraint_name", None)
    if constraint and "username" in constraint:
        logger.error("Signup username constraint conflict: %s", constraint)
        return "We couldn't assign a sign-in identifier. Please submit the registration again."
    logger.error(
        "Signup failed with database constraint %s",
        constraint or "unknown",
        exc_info=(type(error), error, error.__traceback__),
    )
    return "We couldn't save this registration because some submitted details conflict with an existing record. Check your details and try again."


def dashboard_for(user):
    if user.role == User.Role.DOCTOR:
        return "doctors:dashboard"
    if user.role == User.Role.ADMIN:
        return "core:admin_dashboard"
    return "appointments:patient_dashboard"


def role_required(role):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("accounts:login")
            if request.user.role != role:
                messages.error(request, "That dashboard is not available for your account role.")
                return redirect(dashboard_for(request.user))
            return view_func(request, *args, **kwargs)
        return wrapped
    return decorator


@require_http_methods(["GET", "POST"])
def login_view(request):
    selected_role = request.POST.get("role", request.GET.get("role", "PATIENT")).upper()
    if selected_role not in User.Role.values:
        selected_role = User.Role.PATIENT

    if request.method == "POST":
        identifier = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        candidate = User.objects.filter(email__iexact=identifier).first()
        if candidate is None:
            candidate = User.objects.filter(username__iexact=identifier).first()
        user = authenticate(request, username=candidate.get_username(), password=password) if candidate else None
        if user is None:
            AuditLog.objects.create(
                actor=candidate,
                actor_email=candidate.email if candidate else identifier[:254],
                actor_role=candidate.role if candidate else "",
                action="LOGIN_FAILED",
                target="Sign in",
                outcome=AuditLog.Outcome.BLOCKED,
            )
            messages.error(request, "Email or password was not recognized.")
        elif user.role != selected_role:
            messages.error(request, "Choose the role assigned to your account and try again.")
        else:
            login(request, user)
            record_audit_event(actor=user, action="LOGIN_SUCCESS", target="Sign in")
            return redirect(dashboard_for(user))

    return render(request, "accounts/login.html", {"selected_role": selected_role})


@require_http_methods(["GET", "POST"])
def register_patient(request):
    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")
        phone = request.POST.get("phone", "").strip()
        date_of_birth = request.POST.get("date_of_birth", "").strip()
        address = request.POST.get("address", "").strip()

        if not all((full_name, email, phone, date_of_birth, address, password)):
            messages.error(request, "Complete each required field to create your account.")
        elif password != confirm_password:
            messages.error(request, "The passwords do not match.")
        elif User.objects.filter(email__iexact=email).exists():
            messages.error(request, "An account already exists for that email address.")
        else:
            first_name, _, last_name = full_name.partition(" ")
            candidate = User(
                username=username_for_email(email),
                email=email,
                first_name=first_name,
                last_name=last_name,
                role=User.Role.PATIENT,
                phone=phone,
            )
            try:
                validate_password(password, user=candidate)
                with transaction.atomic():
                    candidate.set_password(password)
                    candidate.save()
                    Patient.objects.create(
                        user=candidate,
                        phone=phone,
                        date_of_birth=date_of_birth,
                        address=address,
                    )
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            except IntegrityError as exc:
                messages.error(request, integrity_error_message(email, exc, phone=phone))
            else:
                messages.success(request, "Your patient account is ready. You can now sign in.")
                return redirect("accounts:login")

    return render(request, "accounts/register_patient.html")


@require_http_methods(["GET", "POST"])
def register_doctor(request):
    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        email = request.POST.get("email", "").strip().lower()
        license_number = request.POST.get("license_number", "").strip()
        specialization = request.POST.get("department", "").strip()
        qualification = request.POST.get("qualification", "").strip()
        license_document = request.FILES.get("license_document")
        password = request.POST.get("password", "")

        if not all((full_name, email, license_number, specialization, qualification, password)):
            messages.error(request, "Complete each required field to submit your registration.")
        elif license_document and not license_document.name.lower().endswith((".pdf", ".jpg", ".jpeg", ".png")):
            messages.error(request, "Upload the NMC certificate as a PDF, JPG, or PNG file.")
        elif User.objects.filter(email__iexact=email).exists():
            messages.error(request, "An account already exists for that email address.")
        elif Doctor.objects.filter(license_number__iexact=license_number).exists():
            messages.error(request, "That medical license number is already registered.")
        else:
            first_name, _, last_name = full_name.partition(" ")
            candidate = User(
                username=username_for_email(email),
                email=email,
                first_name=first_name,
                last_name=last_name,
                role=User.Role.DOCTOR,
            )
            try:
                validate_password(password, user=candidate)
                with transaction.atomic():
                    candidate.set_password(password)
                    candidate.save()
                    department, _ = Department.objects.get_or_create(name=specialization)
                    Doctor.objects.create(
                        user=candidate,
                        department=department,
                        qualification=qualification,
                        license_number=license_number,
                        license_document=license_document,
                    )
            except ValidationError as exc:
                messages.error(request, "; ".join(exc.messages))
            except IntegrityError as exc:
                messages.error(request, integrity_error_message(email, exc, license_number=license_number))
            else:
                messages.success(request, "Your doctor registration is submitted and pending verification.")
                return redirect("accounts:login")

    return render(request, "accounts/register_doctor.html")


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        record_audit_event(actor=request.user, action="LOGOUT", target="Sign out")
    logout(request)
    messages.info(request, "You have signed out.")
    return redirect("core:home")
