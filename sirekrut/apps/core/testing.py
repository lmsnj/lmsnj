"""Pembantu pembuatan data untuk test (data fiktif)."""
import datetime

from django.contrib.auth import get_user_model

from apps.akun.models import Peran
from apps.sekolah.models import Jurusan, PeriodeRekrutmen, Sekolah

PASSWORD = "sandi-uji-123"


def buat_sekolah(slug="sekolah-a", nama=None, **kw):
    return Sekolah.objects.create(nama=nama or f"SMK Uji {slug.upper()}", slug=slug, **kw)


def buat_user(username, peran=Peran.ADMIN_SEKOLAH, sekolah=None, **kw):
    User = get_user_model()
    user = User.objects.create_user(username=username, password=PASSWORD, **kw)
    profil = user.profil
    profil.peran = peran
    profil.sekolah = sekolah
    profil.save()
    # muat ulang agar cache izin tidak basi
    return User.objects.get(pk=user.pk)


def buat_periode(sekolah, nama="SPMB 2027/2028", aktif=True, **kw):
    data = dict(
        tgl_mulai=datetime.date(2026, 12, 1),
        tgl_selesai=datetime.date(2027, 7, 31),
        target_total=200,
        is_aktif=aktif,
    )
    data.update(kw)
    return PeriodeRekrutmen.objects.create(sekolah=sekolah, nama=nama, **data)


def buat_jurusan(sekolah, kode="RPL", nama="Rekayasa Perangkat Lunak", **kw):
    return Jurusan.objects.create(sekolah=sekolah, kode=kode, nama=nama, **kw)
