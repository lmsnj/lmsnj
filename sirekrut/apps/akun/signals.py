from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Peran, Profil


@receiver(post_save, sender=settings.AUTH_USER_MODEL, dispatch_uid="akun_buat_profil")
def buat_profil(sender, instance, created, raw=False, **kwargs):
    """Setiap user otomatis punya Profil. Superuser → peran Super Admin."""
    if raw or not created:
        return
    if hasattr(instance, "profil"):
        return
    peran = Peran.SUPER_ADMIN if instance.is_superuser else Peran.ANGGOTA
    Profil.objects.create(user=instance, peran=peran)
