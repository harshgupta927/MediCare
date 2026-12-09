from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Department, Doctor, Patient, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Healthcare role", {"fields": ("role",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Healthcare role", {"fields": ("email", "role")}),)
    list_display = ("username", "email", "first_name", "last_name", "role", "is_staff")
    search_fields = ("username", "email", "first_name", "last_name")


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("user", "phone", "date_of_birth")
    search_fields = ("user__email", "user__first_name", "user__last_name", "phone")


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("user", "department", "license_number", "verification_status")
    list_filter = ("verification_status", "department")
    search_fields = ("user__email", "user__first_name", "user__last_name", "license_number")
