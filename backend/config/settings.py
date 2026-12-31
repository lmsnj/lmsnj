"""
Pengaturan Django untuk LMS SMKS Nurul Jadid.

Nilai yang berbeda antar lingkungan (rahasia, debug, host) dibaca dari file `.env`.
Lihat `.env.example` untuk daftar variabelnya.
"""

import os
import warnings
from datetime import timedelta
from pathlib import Path

from corsheaders.defaults import default_headers
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def env_list(name, default=""):
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


def env_bool(name, default="False"):
    return os.getenv(name, default).lower() in ("1", "true", "yes")


DEBUG = env_bool("DEBUG")

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY or SECRET_KEY.startswith("ganti"):
    if not DEBUG:
        # Jangan pernah berjalan di produksi dengan kunci bawaan: token login bisa dipalsukan.
        raise ImproperlyConfigured("SECRET_KEY belum diatur di file .env.")
    SECRET_KEY = "django-insecure-hanya-untuk-pengembangan"

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Pihak ketiga
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    # Aplikasi LMS
    "apps.common",
    "apps.schools",
    "apps.accounts",
    "apps.academics",
    "apps.materials",
    "apps.tasks",
    "apps.dashboard",
    "apps.announcements",
    "apps.schedule",
    "apps.attendance",
    "apps.payments",
    "apps.exams",
    "apps.chat",
    "apps.assessments",
    "apps.learning_media",
    "apps.branding",
    "apps.school_settings",
    "apps.grading",
    "apps.qr_quiz",
    "apps.monitoring",
    "apps.rapor",
    "apps.access",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Menyajikan file statis (CSS/JS halaman admin Django) di produksi tanpa server tambahan.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Monitoring (Tahap 8): hanya menulis log aktivitas setelah respons selesai, tidak mengubahnya.
    "apps.monitoring.activity.ActivityLogMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Bawaan SQLite. Untuk produksi bisa diganti ke PostgreSQL/MySQL lewat .env
# (lihat docs/DEPLOY.md), tanpa mengubah kode.
DB_ENGINE = os.getenv("DB_ENGINE", "sqlite")
if DB_ENGINE == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.getenv("DB_NAME") or BASE_DIR / "db.sqlite3",
            # Banyak siswa menyimpan jawaban ujian bersamaan. Tanpa ini SQLite bisa langsung menolak
            # dengan "database is locked" (error 500):
            # - IMMEDIATE: transaksi mengambil kunci tulis di awal, jadi antre (menunggu `timeout`),
            #   bukan gagal saat naik dari baca ke tulis di tengah transaksi;
            # - WAL: pembaca tidak terhalang penulis; synchronous=NORMAL aman untuk WAL dan lebih cepat.
            "OPTIONS": {
                "timeout": 20,
                "transaction_mode": "IMMEDIATE",
                "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
            },
        }
    }
elif DB_ENGINE in ("postgresql", "mysql"):
    DATABASES = {
        "default": {
            "ENGINE": f"django.db.backends.{DB_ENGINE}",
            "NAME": os.getenv("DB_NAME", "lms_smknj"),
            "USER": os.getenv("DB_USER", ""),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "localhost"),
            "PORT": os.getenv("DB_PORT", ""),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    raise ImproperlyConfigured("DB_ENGINE harus salah satu dari: sqlite, postgresql, mysql.")

AUTH_USER_MODEL = "accounts.User"

# Hash password lebih ringan untuk hosting 1 CPU (alasan di apps/accounts/hashers.py); algoritmanya sama dengan
# bawaan (pbkdf2_sha256), jadi hash lama tetap bisa diperiksa. Sisanya = daftar bawaan Django.
PASSWORD_HASHERS = [
    "apps.accounts.hashers.SchoolPBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


LANGUAGE_CODE = "id"

TIME_ZONE = "Asia/Jakarta"

USE_I18N = True

USE_TZ = True


STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Folder staticfiles baru ada setelah `collectstatic` (saat deploy). Saat pengembangan
# dan test, abaikan peringatan WhiteNoise bahwa folder itu belum ada.
warnings.filterwarnings("ignore", message="No directory at")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# Batas ukuran file upload (materi & tugas), dalam MB.
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))
# Django membatasi body request non-file; beri ruang untuk file + field lain.
DATA_UPLOAD_MAX_MEMORY_SIZE = (MAX_UPLOAD_SIZE_MB + 1) * 1024 * 1024

# Pembuat soal otomatis (AI). Kosong = fitur "Buat Asesmen Otomatis" nonaktif.
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
AI_MODEL = os.getenv("AI_MODEL", "claude-opus-5-5")
# Batas ukuran file video soal video interaktif (MB). Video diputar lewat streaming, bukan diunduh utuh.
MAX_VIDEO_UPLOAD_MB = int(os.getenv("MAX_VIDEO_UPLOAD_MB", "100"))
# Foto, dokumen, dan pesan suara di Ruang Obrolan dihapus setelah sekian hari (teks pesannya tetap ada).
CHAT_FILE_DAYS = int(os.getenv("CHAT_FILE_DAYS", "180"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# LMS ini belum mengirim email. Saat pengembangan email ditampilkan di konsol; di produksi
# memakai SMTP bawaan Django (baru terpakai jika kelak ada fitur email, mis. lupa password).
MAILERS = {
    "default": {
        "BACKEND": (
            "django.core.mail.backends.console.EmailBackend"
            if DEBUG
            else "django.core.mail.backends.smtp.EmailBackend"
        ),
    },
}


# Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        # JWT biasa + Mode Admin untuk guru yang diberi Hak Akses (header X-Mode).
        "apps.access.authentication.ModeJWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPagination",
    "EXCEPTION_HANDLER": "apps.common.exceptions.api_exception_handler",
    # Nilai desimal dikirim sebagai angka (87.5), bukan string ("87.50").
    "COERCE_DECIMAL_TO_STRING": False,
    "DEFAULT_THROTTLE_RATES": {
        # Login: per akun (tebak password) dan per alamat IP (satu sekolah = satu IP, jadi longgar).
        "login": "10/min",
        "login_network": "300/min",
        # Mencegah spam pesan di Ruang Obrolan.
        "chat": "30/min",
        # Jawaban latihan Media Pembelajaran Interaktif (dinilai di server).
        "media": "120/min",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    # Refresh token lama langsung tidak berlaku setelah dipakai atau setelah logout.
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
}


# CORS: alamat frontend yang boleh mengakses API (pengembangan: Vite di port 5173).
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
# Pola alamat frontend, untuk subdomain per sekolah saat API berada di alamat lain. Contoh
# pengembangan: ^http://[a-z0-9-]+\.localhost:5173$ (smknj.localhost:5173, admin.localhost:5173).
# Di produksi API biasanya satu alamat dengan frontend (/api), jadi tidak perlu diisi.
CORS_ALLOWED_ORIGIN_REGEXES = env_list("CORS_ALLOWED_ORIGIN_REGEXES")

# Konten HTML5/H5P di Media Interaktif dimuat dalam iframe sandbox. Konten TIDAK boleh berasal dari domain LMS
# sendiri (iframe ber-origin sama bisa keluar dari sandbox). Isi domain dasar, mis. "sigmateknologi.my.id"
# (domain & semua subdomainnya ditolak); host di ALLOWED_HOSTS dan CORS_ALLOWED_ORIGINS juga selalu ditolak.
EMBED_BLOCKED_DOMAINS = env_list("EMBED_BLOCKED_DOMAINS")
# Header X-School = sekolah aktif yang dipilih pengguna; X-School-Code = kode sekolah dari
# subdomain (lihat apps/schools/context.py dan domains.py).
CORS_ALLOW_HEADERS = (*default_headers, "x-school", "x-school-code", "x-mode")
# Diperlukan agar form login halaman /admin/ Django berfungsi di domain produksi.
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")


# Keamanan produksi. HTTPS=True hanya jika server sudah memakai sertifikat SSL.
HTTPS = env_bool("HTTPS")
if HTTPS:
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", "True")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "0"))
    # Jika di belakang reverse proxy (Nginx) yang mengurus HTTPS.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
X_FRAME_OPTIONS = "DENY"


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": os.getenv("LOG_LEVEL", "WARNING")},
    # Error 500 selalu tercatat beserta traceback-nya.
    "loggers": {"django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False}},
}
