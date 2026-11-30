"""Pengaturan untuk pengembangan lokal."""
from .base import *  # noqa: F401,F403
from .base import env

DEBUG = env.bool("DEBUG", default=True)
SECRET_KEY = env("SECRET_KEY", default="dev-only-kunci-tidak-aman-jangan-dipakai-di-produksi")
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "[::1]"])

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Percepat test: hasher sandi ringan hanya saat `manage.py test`
import sys  # noqa: E402

if "test" in sys.argv:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    # Berkas unggahan dari test tidak boleh mengotori folder media/ sungguhan.
    import tempfile  # noqa: E402

    MEDIA_ROOT = tempfile.mkdtemp(prefix="sirekrut-test-media-")
    PRIVATE_MEDIA_ROOT = tempfile.mkdtemp(prefix="sirekrut-test-private-")
