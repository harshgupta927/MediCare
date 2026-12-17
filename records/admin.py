from django.contrib import admin

from .models import Consultation, Conversation, DoctorNotification, MedicalRecord, Message, Notification, Prescription


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display = ("title", "patient", "category", "doctor", "recorded_at")
    list_filter = ("category", "recorded_at")
    search_fields = ("title", "patient__email", "patient__first_name", "patient__last_name")
    readonly_fields = ("created_at",)


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = ("diagnosis", "patient", "doctor", "status", "prescribed_at", "valid_until")
    list_filter = ("status", "prescribed_at")
    search_fields = ("diagnosis", "patient__email", "patient__first_name", "patient__last_name", "doctor__email")
    readonly_fields = ("created_at",)


@admin.register(Consultation)
class ConsultationAdmin(admin.ModelAdmin):
    list_display = ("diagnosis", "patient", "doctor", "appointment", "occurred_at")
    list_filter = ("occurred_at",)
    search_fields = ("diagnosis", "patient__email", "doctor__email", "notes")


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("patient", "doctor", "subject", "updated_at")
    search_fields = ("patient__email", "doctor__email", "subject")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("conversation", "sender", "created_at", "read_at")
    search_fields = ("body", "conversation__patient__email", "sender__email")
    readonly_fields = ("created_at",)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "patient", "category", "created_at", "read_at")
    list_filter = ("category", "created_at", "read_at")
    search_fields = ("title", "body", "patient__email")
    readonly_fields = ("created_at",)


@admin.register(DoctorNotification)
class DoctorNotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "doctor", "category", "created_at", "read_at")
    list_filter = ("category", "created_at", "read_at")
    search_fields = ("title", "body", "doctor__email")
    readonly_fields = ("created_at",)
