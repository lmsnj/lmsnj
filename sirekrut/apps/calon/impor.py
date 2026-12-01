"""Import calon murid (lead) dari Excel/Word/CSV."""
from django import forms
from django.core.exceptions import ValidationError

from apps.core.impor import BarisDilewati, BarisGalat, Impor, Kolom, jenis_kelamin, ya
from apps.core.utils import normalisasi_wa, validasi_no_wa
from apps.promosi.models import Sumber
from apps.sekolah.models import Jurusan

from .forms import cocokkan_sekolah_asal
from .models import Calon, StatusCalon, nama_mirip


class ImporCalon(Impor):
    kode = "calon"
    judul = "Calon murid"
    keterangan = "Data peminat dari kunjungan sekolah, brosur, atau daftar dari guru BK mitra."
    nama_sheet = "Calon"
    izin = ("calon.import_calon", "calon.add_calon")
    kolom = [
        Kolom("nama", "Nama calon", wajib=True, contoh="Ahmad Fauzi"),
        Kolom("jenis_kelamin", "Jenis kelamin (L/P)", wajib=True, contoh="L", alias=("jenis kelamin", "l/p", "jk")),
        Kolom("asal_sekolah", "Asal sekolah", contoh="MTs Contoh 1"),
        Kolom("kelas", "Kelas", contoh="IX"),
        Kolom("jurusan_1", "Kode jurusan minat 1", contoh="RPL"),
        Kolom("jurusan_2", "Kode jurusan minat 2"),
        Kolom("nama_wali", "Nama orang tua/wali"),
        Kolom("no_wa_wali", "No. WA orang tua/wali", wajib=True, teks=True, contoh="081234567890",
              alias=("no wa wali", "no. wa wali")),
        Kolom("no_wa_siswa", "No. WA siswa", teks=True),
        Kolom("desa", "Desa/kelurahan"),
        Kolom("kecamatan", "Kecamatan"),
        Kolom("kabupaten", "Kabupaten"),
        Kolom("kode_sumber", "Kode sumber"),
        Kolom("catatan", "Catatan"),
        Kolom("persetujuan", "Persetujuan wali (isi: ya)", wajib=True, contoh="ya", alias=("persetujuan",)),
        Kolom("kode_perekrut", "Kode perekrut"),
    ]
    petunjuk = [
        "Persetujuan wali wajib 'ya': hanya impor data yang walinya sudah setuju dihubungi.",
        "Baris dengan no. WA wali sama dan nama mirip dengan data yang ada dilewati (dobel).",
    ]

    def acuan(self, ktx):
        from apps.referensi.models import Perekrut

        return [
            ("Kode jurusan", [[j.kode, j.nama] for j in Jurusan.objects.for_sekolah(ktx.sekolah).filter(is_aktif=True)]),
            ("Kode sumber", [[s.kode_unik, s.nama] for s in Sumber.objects.for_sekolah(ktx.sekolah).filter(periode=ktx.periode)]),
            ("Kode perekrut", [[p.kode_ref, p.nama] for p in Perekrut.objects.for_sekolah(ktx.sekolah).filter(periode=ktx.periode)]),
        ]

    def form_opsi(self, ktx):
        return {"sumber": forms.ModelChoiceField(
            Sumber.objects.for_sekolah(ktx.sekolah).filter(periode=ktx.periode), required=False,
            label="Sumber untuk semua baris (bila kolom kode sumber kosong)", empty_label="— Tidak ada —")}

    def siapkan(self, ktx):
        from apps.referensi.models import Perekrut

        return {
            "jurusan": {j.kode.upper(): j for j in Jurusan.objects.for_sekolah(ktx.sekolah)},
            "sumber": {s.kode_unik: s for s in Sumber.objects.for_sekolah(ktx.sekolah).filter(periode=ktx.periode)},
            "perekrut": {p.kode_ref: p for p in Perekrut.objects.for_sekolah(ktx.sekolah).filter(periode=ktx.periode)},
            "dalam_berkas": [],
        }

    def proses(self, nilai, ktx, st, no_baris, hasil):
        salah = []
        try:
            jk = jenis_kelamin(nilai.get("jenis_kelamin"))
        except BarisGalat as e:
            salah.append(str(e))
            jk = ""
        no_wa = nilai.get("no_wa_wali", "")
        try:
            validasi_no_wa(no_wa)
        except ValidationError:
            salah.append(f"no. WA wali tidak valid ({no_wa or 'kosong'})")
        if not ya(nilai.get("persetujuan")):
            salah.append("persetujuan wali belum 'ya'")
        j1 = st["jurusan"].get(nilai.get("jurusan_1", "").upper()) if nilai.get("jurusan_1") else None
        if nilai.get("jurusan_1") and not j1:
            salah.append(f"kode jurusan '{nilai['jurusan_1']}' tidak dikenal")
        j2 = st["jurusan"].get(nilai.get("jurusan_2", "").upper()) if nilai.get("jurusan_2") else None
        src = st["sumber"].get(nilai.get("kode_sumber", "").lower()) if nilai.get("kode_sumber") else None
        if nilai.get("kode_sumber") and not src:
            salah.append(f"kode sumber '{nilai['kode_sumber']}' tidak dikenal")
        prk = st["perekrut"].get(nilai.get("kode_perekrut", "").lower()) if nilai.get("kode_perekrut") else None
        if nilai.get("kode_perekrut") and not prk:
            salah.append(f"kode perekrut '{nilai['kode_perekrut']}' tidak dikenal")
        if salah:
            raise BarisGalat("; ".join(salah))

        no_norm = normalisasi_wa(no_wa)
        if Calon.objects.cari_duplikat(ktx.sekolah, ktx.periode, no_norm, nilai["nama"]) or any(
            w == no_norm and nama_mirip(n, nilai["nama"]) for w, n in st["dalam_berkas"]
        ):
            raise BarisDilewati(nilai["nama"])
        src = src or ktx.opsi.get("sumber") or (prk.sumber if prk else None)
        sa, sa_lain = cocokkan_sekolah_asal(ktx.sekolah, nilai.get("asal_sekolah"))
        calon = Calon(
            sekolah=ktx.sekolah, periode=ktx.periode, sumber=src, perekrut=prk, nama=nilai["nama"], jenis_kelamin=jk,
            sekolah_asal=sa, sekolah_asal_lain=sa_lain, kelas=nilai.get("kelas") or "IX",
            jurusan_minat_1=j1, jurusan_minat_2=j2, nama_wali=nilai.get("nama_wali", ""),
            no_wa_wali=no_norm, no_wa_siswa=nilai.get("no_wa_siswa", ""), alamat_desa=nilai.get("desa", ""),
            kecamatan=nilai.get("kecamatan", ""), kabupaten=nilai.get("kabupaten", ""),
            catatan=nilai.get("catatan", ""), persetujuan_data=True, status=StatusCalon.BARU,
        )
        if prk:  # dicatat bersamaan dengan simpan agar klaim melihat kanal yang benar
            calon._jejak_tertunda = {"perekrut": prk, "kanal": "impor", "petugas": ktx.user,
                                     "keterangan": f"Import berkas baris {no_baris}"}
        calon.save()
        st["dalam_berkas"].append((no_norm, nilai["nama"]))
        return "dibuat"
