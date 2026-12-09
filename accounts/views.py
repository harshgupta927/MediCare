from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from .models import Department, Doctor, Patient, User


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
        email = request.POST.get("email", "").strip().lower()
        password = request.POST.get("password", "")
        candidate = User.objects.filter(email__iexact=email).first()
        user = authenticate(request, username=candidate.get_username(), password=password) if candidate else None
        if user is None:
            messages.error(request, "Email or password was not recognized.")
        elif user.role != selected_role:
            messages.error(request, "Choose the role assigned to your account and try again.")
        else:
            login(request, user)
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
            candidate = User(username=email, email=email, first_name=first_name, last_name=last_name, role=User.Role.PATIENT)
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
            except (ValidationError, IntegrityError) as exc:
                message = "; ".join(exc.messages) if isinstance(exc, ValidationError) else "That email address is already registered."
                messages.error(request, message)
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
        password = request.POST.get("password", "")

        if not all((full_name, email, license_number, specialization, qualification, password)):
            messages.error(request, "Complete each required field to submit your registration.")
        elif User.objects.filter(email__iexact=email).exists():
            messages.error(request, "An account already exists for that email address.")
        elif Doctor.objects.filter(license_number__iexact=license_number).exists():
            messages.error(request, "That medical license number is already registered.")
        else:
            first_name, _, last_name = full_name.partition(" ")
            candidate = User(username=email, email=email, first_name=first_name, last_name=last_name, role=User.Role.DOCTOR)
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
                    )
            except (ValidationError, IntegrityError) as exc:
                message = "; ".join(exc.messages) if isinstance(exc, ValidationError) else "That registration could not be saved. Check the email and license number."
                messages.error(request, message)
            else:
                messages.success(request, "Your doctor registration is submitted and pending verification.")
                return redirect("accounts:login")

    return render(request, "accounts/register_doctor.html")


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have signed out.")
    return redirect("core:home")
