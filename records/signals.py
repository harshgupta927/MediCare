from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import MedicalRecord, Message, Notification, Prescription


@receiver(post_save, sender=MedicalRecord)
def notify_patient_of_record(sender, instance, created, **kwargs):
    if created:
        Notification.objects.create(
            patient=instance.patient,
            category=Notification.Category.CLINICAL,
            title="Medical record added",
            body=f"{instance.title} is now available in your medical records.",
            medical_record=instance,
        )


@receiver(post_save, sender=Prescription)
def notify_patient_of_prescription(sender, instance, created, **kwargs):
    if created:
        Notification.objects.create(
            patient=instance.patient,
            category=Notification.Category.CLINICAL,
            title="New digital prescription",
            body=f"A prescription for {instance.diagnosis} was added to your account.",
            prescription=instance,
        )


@receiver(post_save, sender=Message)
def notify_patient_of_reply(sender, instance, created, **kwargs):
    if created and instance.sender_id != instance.conversation.patient_id:
        Notification.objects.create(
            patient=instance.conversation.patient,
            category=Notification.Category.MESSAGE,
            title="New care message",
            body=f"You received a message from {instance.sender or 'MediCare Care Desk'}.",
            conversation=instance.conversation,
        )
