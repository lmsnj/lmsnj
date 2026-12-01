"""
Pengaturan dasar SIREKRUT (dipakai bersama oleh dev & prod).

Nilai rahasia/berbeda per lingkungan dibaca dari file `.env` di root proyek
memakai django-environ. Lihat `.env.example`.
"""
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, []),
    CSRF_TRUSTED_ORIGINS=(list, []),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY", default="")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env("CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    # App lokal. Urutan penting: `akun` setelah `sekolah` agar izin (permission)
    # milik app lain sudah ada saat grup peran disinkronkan pada post_migrate.
    "apps.core",
    "apps.sekolah",
    "apps.rencana",
    "apps.promosi",
    "apps.calon",
    "apps.referensi",
    "apps.insentif",
    "apps.acara",
    "apps.pendaftaran",
    "apps.dashboard",
    "apps.notifikasi",
    "apps.langganan",
    "apps.akun",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "apps.langganan.middleware.LanggananMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.sekolah_aktif",
                "apps.core.context_processors.aset",
                "apps.insentif.context_processors.pemutus_insentif",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Database: default SQLite; produksi pakai DATABASE_URL (mysql://, postgres://)
DATABASES = {
    "default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
}
if DATABASES["default"]["ENGINE"] == "django.db.backends.mysql":
    # MySQL/MariaDB cPanel: utf8mb4 (emoji & nama berhuruf khusus) + mode ketat.
    DATABASES["default"].setdefault("OPTIONS", {}).update({
        "charset": "utf8mb4",
        "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
    })
    DATABASES["default"]["CONN_MAX_AGE"] = env.int("CONN_MAX_AGE", default=60)
    try:
        import MySQLdb  # noqa: F401  (mysqlclient, bila berhasil dipasang)
    except ImportError:
        try:
            # PyMySQL murni Python: tidak perlu kompilasi, cocok untuk hosting cPanel.
            import pymysql

            pymysql.version_info = (2, 2, 1, "final", 0)  # Django 5.2 memeriksa versi mysqlclient
            pymysql.install_as_MySQLdb()
        except ImportError:
            pass

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTHENTICATION_BACKENDS = [
    "apps.akun.backends.UsernameAtauEmailBackend",
]

CSRF_FAILURE_VIEW = "apps.core.views.csrf_gagal"

LOGIN_URL = "akun:masuk"
LOGIN_REDIRECT_URL = "core:beranda"
LOGOUT_REDIRECT_URL = "akun:masuk"

# Bahasa & zona waktu
LANGUAGE_CODE = "id"
LANGUAGES = [("id", "Bahasa Indonesia")]
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True
USE_THOUSAND_SEPARATOR = True
FORMAT_MODULE_PATH = ["config.formats"]

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = env("STATIC_ROOT", default=str(BASE_DIR / "staticfiles"))

MEDIA_URL = "media/"
MEDIA_ROOT = env("MEDIA_ROOT", default=str(BASE_DIR / "media"))

# Berkas pendaftaran (KK, akta, ijazah…) disimpan DI LUAR folder publik dan hanya
# dilayani lewat view yang memeriksa izin (SPEC bag. 9). Jangan arahkan ke public_html.
PRIVATE_MEDIA_ROOT = env("PRIVATE_MEDIA_ROOT", default=str(BASE_DIR / "private_media"))

# Alamat publik aplikasi untuk isi QR Code, mis. https://sirekrut.sekolah.sch.id
# Kosongkan = pakai alamat dari request (saat dev: 127.0.0.1, tidak bisa discan HP lain).
SITE_URL = env("SITE_URL", default="").rstrip("/")

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Alamat Admin Django; ganti di produksi agar tidak mudah ditebak pemindai otomatis.
ADMIN_URL = env("ADMIN_URL", default="django-admin/").strip("/") + "/"

# Tailwind: "auto" = pakai static/css/tailwind.css bila sudah di-build, selain itu CDN.
# "cdn" = selalu CDN, "build" = selalu berkas hasil build (lihat README → Build CSS).
TAILWIND_MODE = env("TAILWIND_MODE", default="auto")

# Batas percobaan login gagal per IP+username (lalu dikunci sementara)
LOGIN_MAKS_GAGAL = 5
LOGIN_KUNCI_DETIK = 15 * 60

LOG_FILE = env("LOG_FILE", default="")
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"biasa": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"}},
    "handlers": {
        "null": {"class": "logging.NullHandler"},
        "console": {"class": "logging.StreamHandler", "formatter": "biasa"},
        **({"berkas": {"class": "logging.handlers.RotatingFileHandler", "filename": LOG_FILE,
                       "maxBytes": 5 * 1024 * 1024, "backupCount": 3, "formatter": "biasa"}} if LOG_FILE else {}),
    },
    "root": {"handlers": ["console"] + (["berkas"] if LOG_FILE else []), "level": "WARNING"},
    "loggers": {
        "apps": {"level": env("LOG_LEVEL", default="INFO"), "propagate": True},
        # host asing dari pemindai bot: cukup dibalas 400, tidak perlu memenuhi log
        "django.security.DisallowedHost": {"handlers": ["null"], "propagate": False},
    },
}

# Batas unggah (logo, foto jurusan) — 2 MB
UKURAN_MAKS_GAMBAR = 2 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
