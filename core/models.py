from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    class Outcome(models.TextChoices):
        SUCCESS = "SUCCESS", "Success"
        BLOCKED = "BLOCKED", "Blocked"

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="audit_events")
    actor_email = models.EmailField(blank=True)
    actor_role = models.CharField(max_length=12, blank=True)
    action = models.CharField(max_length=80)
    target = models.CharField(max_length=255, blank=True)
    outcome = models.CharField(max_length=12, choices=Outcome.choices, default=Outcome.SUCCESS)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.action} by {self.actor_email or 'Unknown'}"


def record_audit_event(*, actor, action, target="", outcome=AuditLog.Outcome.SUCCESS):
    return AuditLog.objects.create(
        actor=actor,
        actor_email=actor.email if actor else "",
        actor_role=actor.role if actor else "",
        action=action,
        target=str(target)[:255],
        outcome=outcome,
    )


class PlatformSettings(models.Model):
    """The platform has one editable settings record, stored at primary key 1."""

    network_name = models.CharField(max_length=150, default="MediCare Health Technologies India")
    verification_sla_hours = models.PositiveSmallIntegerField(default=24)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="platform_settings_updates"
    )

    class Meta:
        verbose_name = "platform settings"
        verbose_name_plural = "platform settings"

    def __str__(self):
        return self.network_name
