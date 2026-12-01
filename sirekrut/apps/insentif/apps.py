from django.apps import AppConfig


class InsentifConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.insentif"
    verbose_name = "Insentif Perekrut"

    def ready(self):
        from . import signals  # noqa: F401
        from .wa import daftarkan_jenis_wa

        daftarkan_jenis_wa()
