"""Import perekrut (alumni, guru BK mitra, wali santri, ...)."""
from django.core.exceptions import ValidationError

from apps.core.impor import BarisDilewati, BarisGalat, Impor, Kolom
from apps.core.utils import normalisasi_wa, validasi_no_wa

from .models import Perekrut


def _kategori(nilai):
    v = (nilai or "").strip().lower()
    for kode, label in Perekrut.Kategori.choices:
        if v and (v == kode or v == label.lower() or v in label.lower().split("/")):
            return kode
    if "bk" in v:
        return Perekrut.Kategori.GURU_BK_MITRA
    if "wali" in v:
        return Perekrut.Kategori.WALI_SANTRI
    if "guru" in v or "karyawan" in v:
        return Perekrut.Kategori.GURU
    if "siswa" in v:
        return Perekrut.Kategori.SISWA
    if v:
        return Perekrut.Kategori.LAINNYA
    return Perekrut.Kategori.ALUMNI


class ImporPerekrut(Impor):
    kode = "perekrut"
    judul = "Perekrut"
    keterangan = "Alumni, guru BK mitra, wali santri, dan lainnya. Tiap perekrut otomatis mendapat link & QR referensi."
    nama_sheet = "Perekrut"
    izin = ("referensi.add_perekrut",)
    kolom = [
        Kolom("nama", "Nama perekrut", wajib=True, contoh="Ust. Ahmad (alumni 2015)"),
        Kolom("kategori", "Kategori", contoh="alumni"),
        Kolom("no_wa", "No. WA", teks=True, contoh="081234567890"),
        Kolom("keterangan", "Catatan untuk perekrut"),
        Kolom("pj_sekolah", "PJ untuk sekolah asal", alias=("pj sekolah asal", "pj sekolah")),
    ]
    petunjuk = ["Kategori: alumni, siswa, guru, wali santri, guru BK mitra, lainnya.",
                "PJ untuk sekolah asal: isi nama MTs/SMP (sama persis dengan data sekolah asal) bila orang ini guru BK/"
                "penanggung jawab di sana; semua siswa dari sekolah itu dihitung untuknya.",
                "No. WA sama dengan perekrut yang sudah ada di periode ini = dilewati (dobel)."]

    def proses(self, nilai, ktx, st, no_baris, hasil):
        no = ""
        if nilai.get("no_wa"):
            try:
                validasi_no_wa(nilai["no_wa"])
            except ValidationError:
                raise BarisGalat(f"no. WA tidak valid ({nilai['no_wa']})")
            no = normalisasi_wa(nilai["no_wa"])
            if Perekrut.objects.filter(periode=ktx.periode, no_wa=no).exists():
                raise BarisDilewati(f"{nilai['nama']} (no. WA sudah terdaftar)")
        elif Perekrut.objects.filter(periode=ktx.periode, nama__iexact=nilai["nama"]).exists():
            raise BarisDilewati(f"{nilai['nama']} (nama sudah terdaftar)")
        sa = None
        if nilai.get("pj_sekolah"):
            from apps.promosi.models import SekolahAsal

            sa = SekolahAsal.objects.for_sekolah(ktx.sekolah).filter(nama__iexact=nilai["pj_sekolah"].strip()).first()
            if sa is None:
                raise BarisGalat(f"sekolah asal '{nilai['pj_sekolah']}' belum ada (import sekolah asal dulu)")
            if Perekrut.objects.filter(periode=ktx.periode, sekolah_asal=sa).exists():
                raise BarisDilewati(f"{nilai['nama']} ({sa.nama} sudah punya PJ)")
        Perekrut.objects.create(periode=ktx.periode, nama=nilai["nama"][:150], kategori=_kategori(nilai.get("kategori")),
                                no_wa=no, keterangan_hadiah=nilai.get("keterangan", ""), sekolah_asal=sa)
        return "dibuat"
