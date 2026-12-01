"""Import daftar sekolah asal (MTs/SMP sasaran promosi)."""
from django.core.exceptions import ValidationError

from apps.core.impor import BarisGalat, Impor, Kolom
from apps.core.utils import normalisasi_wa, validasi_no_wa

from .models import SekolahAsal


def _pilihan(nilai, choices, default):
    v = (nilai or "").strip().lower()
    for kode, label in choices:
        if v in (str(kode).lower(), str(label).lower()):
            return kode
    return default


class ImporSekolahAsal(Impor):
    kode = "sekolah-asal"
    judul = "Sekolah asal (MTs/SMP)"
    keterangan = "Daftar MTs/SMP sasaran promosi beserta kontak guru BK. Nama yang sudah ada diperbarui."
    nama_sheet = "Sekolah Asal"
    izin = ("promosi.add_sekolahasal", "promosi.change_sekolahasal")
    butuh_periode = False
    bisa_perbarui = True
    kolom = [
        Kolom("nama", "Nama sekolah", wajib=True, contoh="MTs Contoh 1"),
        Kolom("jenjang", "Jenjang (MTs/SMP/lainnya)", contoh="MTs", alias=("jenjang",)),
        Kolom("alamat", "Alamat"),
        Kolom("kecamatan", "Kecamatan", contoh="Paiton"),
        Kolom("kabupaten", "Kabupaten/kota", contoh="Probolinggo", alias=("kabupaten",)),
        Kolom("nama_kontak", "Nama kontak (guru BK/kepala)", alias=("nama kontak",)),
        Kolom("no_wa_kontak", "No. WA kontak", teks=True),
        Kolom("prioritas", "Prioritas (tinggi/sedang/rendah)", alias=("prioritas",)),
        Kolom("catatan", "Catatan"),
    ]

    def proses(self, nilai, ktx, st, no_baris, hasil):
        nama = nilai["nama"][:150]
        sa = SekolahAsal.objects.for_sekolah(ktx.sekolah).filter(nama__iexact=nama).first()
        aksi = "diperbarui" if sa else "dibuat"
        sa = sa or SekolahAsal(sekolah=ktx.sekolah, nama=nama)
        if nilai.get("jenjang") or aksi == "dibuat":
            sa.jenjang = _pilihan(nilai.get("jenjang"), SekolahAsal.Jenjang.choices, SekolahAsal.Jenjang.MTS)
        if nilai.get("prioritas") or aksi == "dibuat":
            sa.prioritas = _pilihan(nilai.get("prioritas"), SekolahAsal.Prioritas.choices, SekolahAsal.Prioritas.SEDANG)
        for f in ("alamat", "kecamatan", "kabupaten", "nama_kontak", "catatan"):
            if nilai.get(f):
                setattr(sa, f, nilai[f])
        if nilai.get("no_wa_kontak"):
            try:
                validasi_no_wa(nilai["no_wa_kontak"])
            except ValidationError:
                raise BarisGalat(f"no. WA kontak tidak valid ({nilai['no_wa_kontak']})")
            sa.no_wa_kontak = normalisasi_wa(nilai["no_wa_kontak"])
        sa.save()
        return aksi
