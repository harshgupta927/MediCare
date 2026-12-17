from django.contrib import admin
from .models import Appointment, DoctorAvailability, DoctorBlockedDate


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("patient", "doctor", "scheduled_at", "status")
    list_filter = ("status", "scheduled_at")
    search_fields = ("patient__user__email", "doctor__user__email", "reason")


@admin.register(DoctorAvailability)
class DoctorAvailabilityAdmin(admin.ModelAdmin):
    list_display = ("doctor", "starts_at", "ends_at")
    list_filter = ("starts_at",)


@admin.register(DoctorBlockedDate)
class DoctorBlockedDateAdmin(admin.ModelAdmin):
    list_display = ("doctor", "date", "reason")
    list_filter = ("date",)
