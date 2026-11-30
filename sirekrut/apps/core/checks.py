"""Pemeriksaan konfigurasi SIREKRUT (jalankan: python manage.py check --deploy)."""
from pathlib import Path

from django.conf import settings
from django.core.checks import Error, Tags, Warning, register


def _di_dalam(anak, induk):
    try:
        Path(anak).resolve().relative_to(Path(induk).resolve())
        return True
    except ValueError:
        return False


@register(Tags.security)
def cek_berkas_privat(app_configs, **kwargs):
    masalah = []
    for nama in ("MEDIA_ROOT", "STATIC_ROOT"):
        induk = getattr(settings, nama, None)
        if induk and _di_dalam(settings.PRIVATE_MEDIA_ROOT, induk):
            masalah.append(Error(
                f"PRIVATE_MEDIA_ROOT berada di dalam {nama}: berkas pendaftaran (KK, akta) bisa diakses publik.",
                hint="Arahkan PRIVATE_MEDIA_ROOT ke folder di luar public_html/media.", id="sirekrut.E001"))
    return masalah


@register(Tags.security, deploy=True)
def cek_produksi(app_configs, **kwargs):
    masalah = []
    if not settings.SITE_URL:
        masalah.append(Warning("SITE_URL kosong: QR Code & link di pesan WA memakai alamat dari request/cron.",
                               hint="Isi SITE_URL=https://alamat-aplikasi di .env.", id="sirekrut.W001"))
    elif not settings.SITE_URL.startswith("https://"):
        masalah.append(Warning("SITE_URL tidak memakai https://.", id="sirekrut.W002"))
    if settings.ADMIN_URL == "django-admin/":
        masalah.append(Warning("ADMIN_URL masih bawaan (django-admin/).",
                               hint="Isi ADMIN_URL dengan alamat yang sulit ditebak di .env.", id="sirekrut.W003"))
    from apps.core.context_processors import _tailwind_build

    if not _tailwind_build():
        masalah.append(Warning("Tailwind masih memakai CDN (tidak disarankan untuk produksi).",
                               hint="Build CSS: lihat README bagian “Build CSS Tailwind”.", id="sirekrut.W004"))
    return masalah
