from django.apps import AppConfig


class AccessConfig(AppConfig):
    """Hak Akses dinamis: fitur admin yang dipinjamkan Super Admin ke guru (per jabatan atau per akun)."""

    name = "apps.access"
    verbose_name = "Hak Akses"
