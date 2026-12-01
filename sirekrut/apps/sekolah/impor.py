"""Import jurusan (+ kuota periode aktif)."""
from apps.core.impor import BarisGalat, Impor, Kolom, angka, ya

from .models import Jurusan, KuotaJurusan


class ImporJurusan(Impor):
    kode = "jurusan"
    judul = "Jurusan & kuota"
    keterangan = "Daftar jurusan beserta deskripsi, prospek kerja, dan kuota periode aktif. Kode yang sudah ada diperbarui."
    nama_sheet = "Jurusan"
    izin = ("sekolah.add_jurusan", "sekolah.change_jurusan")
    butuh_periode = False
    bisa_perbarui = True
    kolom = [
        Kolom("kode", "Kode jurusan", wajib=True, contoh="RPL"),
        Kolom("nama", "Nama jurusan", wajib=True, contoh="Rekayasa Perangkat Lunak"),
        Kolom("deskripsi", "Deskripsi"),
        Kolom("keunggulan", "Keunggulan (pisahkan dengan ;)", alias=("keunggulan",)),
        Kolom("prospek_kerja", "Prospek kerja", contoh="Web Developer, Programmer"),
        Kolom("kuota", "Kuota periode aktif", contoh="34", alias=("kuota",)),
        Kolom("urutan", "Urutan tampil"),
        Kolom("aktif", "Aktif (ya/tidak)", alias=("aktif",)),
    ]
    petunjuk = ["Kuota hanya disimpan bila ada periode aktif. Kosongkan kolom Aktif = tetap aktif."]

    def proses(self, nilai, ktx, st, no_baris, hasil):
        kode = nilai["kode"].strip().upper()[:10]
        j = Jurusan.objects.for_sekolah(ktx.sekolah).filter(kode__iexact=kode).first()
        aksi = "diperbarui" if j else "dibuat"
        j = j or Jurusan(sekolah=ktx.sekolah, kode=kode)
        j.nama = nilai["nama"][:100]
        for f in ("deskripsi", "prospek_kerja"):
            if nilai.get(f):
                setattr(j, f, nilai[f])
        if nilai.get("keunggulan"):
            j.keunggulan = "\n".join(x.strip() for x in nilai["keunggulan"].split(";") if x.strip())
        if nilai.get("urutan"):
            j.urutan = angka(nilai["urutan"], "urutan")
        if nilai.get("aktif"):
            j.is_aktif = ya(nilai["aktif"])
        j.save()
        if nilai.get("kuota"):
            if ktx.periode is None:
                raise BarisGalat("kuota diisi tetapi belum ada periode aktif")
            KuotaJurusan.objects.update_or_create(
                periode=ktx.periode, jurusan=j, defaults={"kuota": angka(nilai["kuota"], "kuota"),
                                                          "sekolah": ktx.sekolah})
        return aksi
