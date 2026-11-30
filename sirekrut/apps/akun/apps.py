from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AkunConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.akun"
    verbose_name = "Akun & Peran"

    def ready(self):
        from . import signals  # noqa: F401
        from .peran import sinkron_grup_peran

        post_migrate.connect(sinkron_grup_peran, sender=self, dispatch_uid="akun_sinkron_grup_peran")
