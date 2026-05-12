from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender='api.Document')
def document_post_save(sender, instance, created, **kwargs):
    from .models import AuditLog
    action = 'created' if instance._state.adding or created else 'updated'
    AuditLog.objects.create(
        actor=instance.created_by,
        action=action,
        model_name='Document',
        object_id=str(instance.id),
        extra={'title': instance.title, 'status': instance.status},
    )
