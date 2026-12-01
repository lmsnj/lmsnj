"""
Pendaftaran kolektif: satu sekolah asal / guru BK / perekrut mendaftarkan banyak siswa sekaligus.

Setiap baris menjadi Pendaftaran berstatus "Menunggu verifikasi" dengan nomor pendaftaran,
terhubung ke data Calon, dan (bila ada) tercatat sebagai hasil perekrut. Berkas (KK, akta, foto)
menyusul diunggah panitia; verifikasi tetap mewajibkan berkas valid.
"""
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.core.impor import BarisDilewati, BarisGalat, Impor, Kolom, angka, jenis_kelamin, tanggal, ya
from apps.core.utils import normalisasi_wa, validasi_no_wa
from apps.promosi.models import SekolahAsal, Sumber
from apps.sekolah.models import Gelombang, Jurusan

from .layanan import _hubungkan_calon, cari_calon_untuk, gelombang_dibuka, kuota_jurusan, nomor_berikutnya, sinkron_calon
from .models import AGAMA, UKURAN_SERAGAM, Pendaftaran, RiwayatStatusPendaftaran, StatusPendaftaran

CATATAN_KOLEKTIF = "Pendaftaran kolektif via import (berkas menyusul)."


class ImporPendaftaranKolektif(Impor):
    kode = "pendaftaran-kolektif"
    judul = "Pendaftaran kolektif"
    keterangan = ("Satu sekolah/guru BK/perekrut mendaftarkan banyak siswa sekaligus. Langsung mendapat nomor "
                  "pendaftaran; berkas diunggah menyusul.")
    nama_sheet = "Pendaftar"
    izin = ("pendaftaran.add_pendaftaran", "pendaftaran.change_pendaftaran")
    kolom = [
        Kolom("nama_lengkap", "Nama lengkap", wajib=True, contoh="Ahmad Fauzi"),
        Kolom("jenis_kelamin", "Jenis kelamin (L/P)", wajib=True, contoh="L", alias=("jenis kelamin", "jk", "l/p")),
        Kolom("nisn", "NISN", teks=True, contoh="0123456789"),
        Kolom("nik", "NIK", teks=True),
        Kolom("tempat_lahir", "Tempat lahir", wajib=True, contoh="Probolinggo"),
        Kolom("tanggal_lahir", "Tanggal lahir (dd/mm/yyyy)", wajib=True, contoh="25/07/2012",
              alias=("tanggal lahir", "tgl lahir")),
        Kolom("agama", "Agama", contoh="Islam"),
        Kolom("alamat", "Alamat (jalan/dusun, RT/RW)", wajib=True, contoh="Dusun Krajan RT 01/RW 02",
              alias=("alamat", "alamat lengkap")),
        Kolom("desa", "Desa/kelurahan", wajib=True, contoh="Karanganyar", alias=("desa",)),
        Kolom("kecamatan", "Kecamatan", wajib=True, contoh="Paiton"),
        Kolom("kabupaten", "Kabupaten/kota", wajib=True, contoh="Probolinggo", alias=("kabupaten",)),
        Kolom("asal_sekolah", "Asal sekolah", contoh="MTs Contoh 1"),
        Kolom("tahun_lulus", "Tahun lulus", contoh="2027"),
        Kolom("nama_ayah", "Nama ayah"),
        Kolom("pekerjaan_ayah", "Pekerjaan ayah"),
        Kolom("nama_ibu", "Nama ibu"),
        Kolom("pekerjaan_ibu", "Pekerjaan ibu"),
        Kolom("nama_wali", "Nama wali (bila bukan ayah/ibu)", alias=("nama wali",)),
        Kolom("no_wa_utama", "No. WA orang tua/wali", wajib=True, teks=True, contoh="081234567890",
              alias=("no wa", "no. wa", "no. wa utama")),
        Kolom("jurusan_1", "Kode jurusan pilihan 1", wajib=True, contoh="RPL", alias=("jurusan 1", "jurusan")),
        Kolom("jurusan_2", "Kode jurusan pilihan 2", alias=("jurusan 2",)),
        Kolom("ukuran_seragam", "Ukuran seragam (S-XXXL)", alias=("ukuran seragam",)),
        Kolom("persetujuan", "Persetujuan orang tua (isi: ya)", wajib=True, contoh="ya", alias=("persetujuan",)),
        Kolom("kode_perekrut", "Kode perekrut"),
    ]
    petunjuk = [
        "Persetujuan orang tua wajib 'ya': pastikan orang tua sudah setuju didaftarkan.",
        "Asal sekolah boleh dikosongkan bila dipilih di form 'Asal sekolah kolektif'.",
        "Siswa yang sudah terdaftar (nama & no. WA cocok, atau NISN sama) dilewati.",
        "Berkas KK, akta, dan foto diunggah panitia di halaman detail tiap pendaftar.",
    ]

    def acuan(self, ktx):
        from apps.referensi.models import Perekrut

        return [
            ("Kode jurusan", [[j.kode, j.nama] for j in Jurusan.objects.for_sekolah(ktx.sekolah).filter(is_aktif=True)]),
            ("Kode perekrut", [[p.kode_ref, p.nama] for p in Perekrut.objects.for_sekolah(ktx.sekolah)
                              .filter(periode=ktx.periode, is_aktif=True)]),
            ("Agama", [[a] for a, _ in AGAMA]),
        ]

    def form_opsi(self, ktx):
        from apps.referensi.models import Perekrut

        return {
            "asal_sekolah": forms.ModelChoiceField(
                SekolahAsal.objects.for_sekolah(ktx.sekolah), required=False, empty_label="— Ikuti kolom di berkas —",
                label="Asal sekolah kolektif"),
            "perekrut": forms.ModelChoiceField(
                Perekrut.objects.for_sekolah(ktx.sekolah).filter(periode=ktx.periode, is_aktif=True), required=False,
                empty_label="— Tidak ada / ikuti kolom kode perekrut —", label="Perekrut yang membawa rombongan ini",
                help_text="Tercatat sebagai jejak 'kolektif' dan tetap perlu konfirmasi orang tua sebelum insentif cair."),
            "sumber": forms.ModelChoiceField(
                Sumber.objects.for_sekolah(ktx.sekolah).filter(periode=ktx.periode), required=False,
                empty_label="— Tidak ada —", label="Sumber (mis. kunjungan ke sekolah tersebut)"),
            "gelombang": forms.ModelChoiceField(
                Gelombang.objects.filter(periode=ktx.periode).order_by("tgl_buka"), required=False,
                empty_label="— Gelombang yang sedang dibuka —", label="Gelombang"),
            "keterangan": forms.CharField(required=False, max_length=200, label="Keterangan rombongan",
                                          help_text="Mis. “Surat MTs Contoh 1 no. 12/2027”. Masuk catatan panitia."),
        }

    def siapkan(self, ktx):
        from apps.referensi.models import Perekrut

        gel = ktx.opsi.get("gelombang") or gelombang_dibuka(ktx.periode)
        if gel is None:
            raise ValidationError("Tidak ada gelombang yang sedang dibuka. Pilih gelombang di form.")
        return {
            "gelombang": gel,
            "jurusan": {j.kode.upper(): j for j in Jurusan.objects.for_sekolah(ktx.sekolah).filter(is_aktif=True)},
            "perekrut": {p.kode_ref: p for p in Perekrut.objects.for_sekolah(ktx.sekolah).filter(periode=ktx.periode)},
            "kuota": {k["jurusan"].pk: k for k in kuota_jurusan(ktx.periode)},
            "nisn": set(Pendaftaran.objects.filter(periode=ktx.periode).exclude(nisn="").values_list("nisn", flat=True)),
        }

    def proses(self, nilai, ktx, st, no_baris, hasil):
        salah = []
        try:
            jk = jenis_kelamin(nilai["jenis_kelamin"])
        except BarisGalat as e:
            salah.append(str(e))
            jk = ""
        try:
            tgl = tanggal(nilai["tanggal_lahir"], "tanggal lahir")
        except BarisGalat as e:
            salah.append(str(e))
            tgl = None
        try:
            validasi_no_wa(nilai["no_wa_utama"])
        except ValidationError:
            salah.append(f"no. WA tidak valid ({nilai['no_wa_utama']})")
        if not ya(nilai["persetujuan"]):
            salah.append("persetujuan orang tua belum 'ya'")
        j1 = st["jurusan"].get(nilai["jurusan_1"].upper())
        if not j1:
            salah.append(f"kode jurusan '{nilai['jurusan_1']}' tidak dikenal")
        j2 = st["jurusan"].get((nilai.get("jurusan_2") or "").upper()) if nilai.get("jurusan_2") else None
        if nilai.get("jurusan_2") and not j2:
            salah.append(f"kode jurusan '{nilai['jurusan_2']}' tidak dikenal")
        nisn = "".join(c for c in nilai.get("nisn", "") if c.isdigit())
        if nisn and len(nisn) != 10:
            salah.append("NISN harus 10 digit")
        nik = "".join(c for c in nilai.get("nik", "") if c.isdigit())
        if nik and len(nik) != 16:
            salah.append("NIK harus 16 digit")
        agama = next((a for a, _ in AGAMA if a.lower() == (nilai.get("agama") or "islam").strip().lower()), None)
        if not agama:
            salah.append(f"agama '{nilai['agama']}' tidak dikenal")
        prk = ktx.opsi.get("perekrut")
        if nilai.get("kode_perekrut"):
            prk = st["perekrut"].get(nilai["kode_perekrut"].strip().lower())
            if not prk:
                salah.append(f"kode perekrut '{nilai['kode_perekrut']}' tidak dikenal")
        asal = nilai.get("asal_sekolah") or (ktx.opsi["asal_sekolah"].nama if ktx.opsi.get("asal_sekolah") else "")
        if not asal:
            salah.append("asal sekolah kosong (isi kolom atau pilih asal sekolah kolektif)")
        if salah:
            raise BarisGalat("; ".join(salah))

        if nisn and nisn in st["nisn"]:
            raise BarisDilewati(f"{nilai['nama_lengkap']} (NISN {nisn} sudah terdaftar)")
        p = Pendaftaran(
            periode=ktx.periode, sekolah=ktx.sekolah, gelombang=st["gelombang"], nama_lengkap=nilai["nama_lengkap"][:150],
            jenis_kelamin=jk, nisn=nisn, nik=nik, tempat_lahir=nilai["tempat_lahir"][:100], tanggal_lahir=tgl,
            agama=agama, alamat_lengkap=nilai["alamat"], desa=nilai["desa"][:100], kecamatan=nilai["kecamatan"][:100],
            kabupaten=nilai["kabupaten"][:100], asal_sekolah=asal[:150],
            tahun_lulus=angka(nilai.get("tahun_lulus"), "tahun lulus", default=0) or None,
            nama_ayah=nilai.get("nama_ayah", "")[:150], pekerjaan_ayah=nilai.get("pekerjaan_ayah", "")[:100],
            nama_ibu=nilai.get("nama_ibu", "")[:150], pekerjaan_ibu=nilai.get("pekerjaan_ibu", "")[:100],
            nama_wali=nilai.get("nama_wali", "")[:150], no_wa_utama=normalisasi_wa(nilai["no_wa_utama"]),
            persetujuan_data=True, jurusan_pilihan_1=j1, jurusan_pilihan_2=j2,
            ukuran_seragam=(nilai.get("ukuran_seragam") or "").upper() if (nilai.get("ukuran_seragam") or "").upper()
            in dict(UKURAN_SERAGAM) else "",
            kode_ref=prk.kode_ref if prk else "", kode_src=ktx.opsi["sumber"].kode_unik if ktx.opsi.get("sumber") else "",
            catatan_panitia=" ".join(x for x in (CATATAN_KOLEKTIF, ktx.opsi.get("keterangan", "")) if x),
        )
        lama = cari_calon_untuk(p)
        if lama is not None and hasattr(lama, "pendaftaran") and not lama.pendaftaran.is_draft:
            raise BarisDilewati(f"{p.nama_lengkap} (sudah terdaftar: {lama.pendaftaran.no_pendaftaran})")
        k = st["kuota"].get(j1.pk)
        if k and k["kuota"] and k["terisi"] >= k["kuota"]:
            raise BarisGalat(f"kuota jurusan {j1.kode} sudah penuh")

        p.calon = _hubungkan_calon(p, kanal="kolektif")
        p.status = StatusPendaftaran.MENUNGGU
        p.diajukan_pada = timezone.now()
        p.no_pendaftaran = nomor_berikutnya(ktx.periode)
        p.save()
        RiwayatStatusPendaftaran.objects.create(pendaftaran=p, petugas=ktx.user, status_lama=StatusPendaftaran.DRAFT,
                                                status_baru=p.status, catatan=CATATAN_KOLEKTIF)
        sinkron_calon(p, petugas=ktx.user)
        if prk:
            from apps.insentif.layanan import catat_jejak
            catat_jejak(p.calon, prk, "kolektif", petugas=ktx.user,
                        keterangan=f"Pendaftaran kolektif {p.no_pendaftaran}" + (f" · {ktx.opsi['keterangan']}"
                                                                             if ktx.opsi.get("keterangan") else ""))
        if k:
            k["terisi"] += 1
        if nisn:
            st["nisn"].add(nisn)
        return "dibuat"
