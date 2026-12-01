"""Pendaftaran relawan/perekrut mandiri: calon perekrut mengisi formulir publik, Humas menyetujui."""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import PendaftaranPerekrut, Perekrut

User = get_user_model()


@transaction.atomic
def setujui(pengajuan, petugas, kategori=None, jadikan_pj=True):
    """Buat akun login (peran Perekrut) + data Perekrut (link/QR/dashboard). Mengembalikan Perekrut."""
    from apps.akun.models import Peran

    pengajuan = PendaftaranPerekrut.objects.select_for_update().get(pk=pengajuan.pk)
    if pengajuan.status != PendaftaranPerekrut.Status.MENUNGGU:
        raise ValidationError(f"Pengajuan {pengajuan.nama} sudah {pengajuan.get_status_display().lower()}.")
    if User.objects.filter(username__iexact=pengajuan.username).exists():
        raise ValidationError(f"Username {pengajuan.username} sudah dipakai akun lain. Tolak dan minta daftar ulang.")
    if Perekrut.objects.filter(periode=pengajuan.periode, no_wa=pengajuan.no_wa).exists():
        raise ValidationError(f"No. WA {pengajuan.nama} sudah terdaftar sebagai perekrut.")
    depan, _, belakang = pengajuan.nama.partition(" ")
    u = User(username=pengajuan.username, first_name=depan[:150], last_name=belakang[:150])
    u.password = pengajuan.password_hash  # sandi pilihan pendaftar (sudah di-hash)
    u.save()
    u.profil.peran, u.profil.sekolah, u.profil.no_wa = Peran.PEREKRUT, pengajuan.sekolah, pengajuan.no_wa
    u.profil.save()
    sa = pengajuan.sekolah_asal if jadikan_pj else None
    if sa and Perekrut.objects.filter(periode=pengajuan.periode, sekolah_asal=sa).exists():
        sa = None  # sekolah itu sudah punya PJ: tetap jadi perekrut biasa
    prk = Perekrut.objects.create(periode=pengajuan.periode, nama=pengajuan.nama, user=u, no_wa=pengajuan.no_wa,
                                  kategori=kategori or pengajuan.kategori, sekolah_asal=sa)
    pengajuan.status = PendaftaranPerekrut.Status.DISETUJUI
    pengajuan.perekrut, pengajuan.diproses_oleh, pengajuan.diproses_pada = prk, petugas, timezone.now()
    pengajuan.save()
    return prk


def tolak(pengajuan, petugas, catatan):
    if pengajuan.status != PendaftaranPerekrut.Status.MENUNGGU:
        raise ValidationError("Pengajuan ini sudah diproses.")
    pengajuan.status = PendaftaranPerekrut.Status.DITOLAK
    pengajuan.catatan_panitia = (catatan or "")[:200]
    pengajuan.diproses_oleh, pengajuan.diproses_pada = petugas, timezone.now()
    pengajuan.save()


def pesan_disetujui(pengajuan, link_masuk, link_dashboard):
    return (f"Assalamu'alaikum {pengajuan.nama}. Terima kasih sudah mendaftar sebagai relawan perekrut "
            f"{pengajuan.sekolah.nama}. Pendaftaran Anda DISETUJUI.\n\nMasuk: {link_masuk}\nUsername: "
            f"{pengajuan.username} (sandi sesuai yang Anda buat saat mendaftar)\n\nLink & QR pribadi untuk dibagikan "
            f"ada di menu Siswa Bawaan Saya, atau dashboard: {link_dashboard}")


@transaction.atomic
def buat_akun_perekrut(perekrut):
    """Buat akun login peran Perekrut untuk data perekrut yang sudah ada. Mengembalikan (user, sandi_awal)."""
    import secrets

    from apps.akun.impor import HURUF_SANDI, _pisah_nama, _username_dari
    from apps.akun.models import Peran

    if perekrut.user_id:
        raise ValidationError(f"{perekrut.nama} sudah punya akun ({perekrut.user.username}).")
    sandi = "".join(secrets.choice(HURUF_SANDI) for _ in range(10))
    depan, belakang = _pisah_nama(perekrut.nama)
    u = User.objects.create_user(username=_username_dari(perekrut.nama), password=sandi,
                                 first_name=depan, last_name=belakang)
    u.profil.peran, u.profil.sekolah, u.profil.no_wa = Peran.PEREKRUT, perekrut.sekolah, perekrut.no_wa
    u.profil.save()
    Perekrut.objects.filter(pk=perekrut.pk).update(user=u)
    perekrut.user = u
    return u, sandi


def pesan_akun_dibuat(perekrut, user, sandi):
    return (f"Akun login untuk {perekrut.nama} dibuat. Username: {user.username} · Sandi awal: {sandi} "
            "(catat sekarang, tidak ditampilkan lagi). Login di halaman masuk panel.")
