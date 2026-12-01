"""Import akun tim sekolah (para Waka, Kajur, panitia) sekaligus."""
import re
import secrets

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from apps.core.impor import BarisDilewati, BarisGalat, Impor, Kolom, ya
from apps.core.utils import normalisasi_wa, validasi_no_wa

from .models import Peran

User = get_user_model()
HURUF_SANDI = "abcdefghjkmnpqrstuvwxyz23456789"


def _peran(nilai):
    v = (nilai or "").strip().lower()
    if not v or "anggota" in v or "panitia" in v:
        return Peran.ANGGOTA
    if "perekrut" in v or "rekrut" in v:
        return Peran.PEREKRUT
    if "kepala" in v:
        return Peran.KEPALA_SEKOLAH
    if "humas" in v or "admin" in v:
        return Peran.ADMIN_SEKOLAH
    raise BarisGalat(f"peran '{nilai}' tidak dikenal (isi: anggota, kepala sekolah, atau ketua humas)")


def _username_dari(nama):
    dasar = re.sub(r"[^a-z0-9]+", "_", nama.lower()).strip("_")[:20] or "staf"
    calon, n = dasar, 2
    while User.objects.filter(username__iexact=calon).exists():
        calon, n = f"{dasar}{n}", n + 1
    return calon


def _pisah_nama(nama):
    bagian = nama.split(" ", 1)
    return bagian[0][:150], (bagian[1] if len(bagian) > 1 else "")[:150]


class ImporTim(Impor):
    kode = "tim"
    judul = "Akun tim (Waka, Kajur, panitia)"
    keterangan = "Buat akun untuk semua Waka, Kajur, dan panitia sekaligus. Sandi awal dibuat otomatis bila kosong."
    nama_sheet = "Tim"
    izin = ("akun.add_profil",)
    butuh_periode = False
    kolom = [
        Kolom("nama", "Nama lengkap", wajib=True, contoh="Budi Santoso, S.Kom"),
        Kolom("jabatan", "Jabatan", contoh="Kajur RPL"),
        Kolom("username", "Username", contoh="budi_rpl"),
        Kolom("no_wa", "No. WA", teks=True, contoh="081234567890"),
        Kolom("email", "Email"),
        Kolom("peran", "Peran (anggota/kepala sekolah/ketua humas/perekrut)", contoh="anggota", alias=("peran",)),
        Kolom("sandi", "Sandi awal"),
        Kolom("wajib_rekrut", "Wajib membawa siswa (ya/tidak)", contoh="ya", alias=("wajib rekrut", "sertifikasi")),
    ]
    petunjuk = [
        "Peran kosong = Anggota Tim / Panitia (cocok untuk Waka & Kajur).",
        "Username kosong = dibuat dari nama. Sandi awal kosong = dibuat acak dan ditampilkan SEKALI setelah import.",
        "Username yang sudah dipakai dilewati.",
    ]

    def proses(self, nilai, ktx, st, no_baris, hasil):
        peran = _peran(nilai.get("peran"))
        username = re.sub(r"[^a-z0-9_]", "", (nilai.get("username") or "").lower())
        if nilai.get("username") and User.objects.filter(username__iexact=username).exists():
            raise BarisDilewati(f"{nilai['nama']} (username {username} sudah dipakai)")
        username = username or _username_dari(nilai["nama"])
        email = (nilai.get("email") or "").strip().lower()
        if email and User.objects.filter(email__iexact=email).exists():
            raise BarisDilewati(f"{nilai['nama']} (email sudah dipakai)")
        no = ""
        if nilai.get("no_wa"):
            try:
                validasi_no_wa(nilai["no_wa"])
            except ValidationError:
                raise BarisGalat(f"no. WA tidak valid ({nilai['no_wa']})")
            no = normalisasi_wa(nilai["no_wa"])
        sandi = nilai.get("sandi") or "".join(secrets.choice(HURUF_SANDI) for _ in range(10))
        if len(sandi) < 8:
            raise BarisGalat("sandi awal minimal 8 karakter")
        depan, belakang = _pisah_nama(nilai["nama"])
        u = User.objects.create_user(username=username, email=email, password=sandi,
                                     first_name=depan, last_name=belakang)
        profil = u.profil
        profil.peran, profil.sekolah, profil.no_wa = peran, ktx.sekolah, no
        profil.jabatan = (nilai.get("jabatan") or "")[:100]
        profil.wajib_rekrut = ya(nilai.get("wajib_rekrut"))
        profil.save()
        if (profil.wajib_rekrut or peran == Peran.PEREKRUT) and ktx.sekolah.periode_aktif:
            from apps.insentif.kewajiban import siapkan_perekrut_guru
            siapkan_perekrut_guru(ktx.sekolah.periode_aktif)
        hasil.catatan.append((no_baris, f"{nilai['nama']} · username: {username} · sandi: "
                                        + ("(sesuai berkas)" if nilai.get("sandi") else sandi)))
        return "dibuat"
