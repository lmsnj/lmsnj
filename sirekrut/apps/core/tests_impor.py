"""Tahap 10: Pusat Import (Excel / Word / CSV), termasuk pendaftaran kolektif."""
import io
import zipfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from openpyxl import Workbook, load_workbook

from apps.akun.models import Peran
from apps.calon.models import Calon, StatusCalon
from apps.insentif.models import JejakReferensi, KlaimInsentif
from apps.pendaftaran.models import Pendaftaran, StatusPendaftaran
from apps.pendaftaran.tests import siapkan_sekolah
from apps.promosi.models import SekolahAsal
from apps.referensi.models import Perekrut
from apps.sekolah.models import Jurusan, KuotaJurusan

from .impor import cari_impor
from .tabel import baca_tabel, buat_docx
from .testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user

User = get_user_model()
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def xlsx(header, baris, nama="data.xlsx", sheet="Data"):
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    ws.append(header)
    for b in baris:
        ws.append(b)
    buf = io.BytesIO()
    wb.save(buf)
    return SimpleUploadedFile(nama, buf.getvalue(), content_type=XLSX)


def judul(kode):
    return [k.judul_template for k in cari_impor(kode).kolom]


class TabelTest(TestCase):
    def test_baca_word_csv_excel(self):
        docx = buat_docx("Uji", ["Nama*", "Kelas"], ["petunjuk"], baris_kosong=2, contoh=[["Ani", "IX"]])
        baris = baca_tabel(SimpleUploadedFile("a.docx", docx))
        self.assertEqual(baris[0], ["Nama*", "Kelas"])
        self.assertEqual(baris[1], ["Ani", "IX"])
        self.assertEqual(len(baris), 2)  # baris kosong di akhir dibuang
        self.assertEqual(baca_tabel(SimpleUploadedFile("a.csv", "Nama;Kelas\nBudi;IX\n".encode("utf-8-sig")))[1],
                         ["Budi", "IX"])
        self.assertEqual(baca_tabel(xlsx(["Nama"], [["Cici"]]))[1], ["Cici"])

    def test_berkas_salah(self):
        from django.core.exceptions import ValidationError

        with self.assertRaisesMessage(ValidationError, "Word"):
            baca_tabel(SimpleUploadedFile("a.docx", b"bukan zip"))
        with self.assertRaisesMessage(ValidationError, ".xlsx"):
            baca_tabel(SimpleUploadedFile("a.pdf", b"%PDF"))
        kosong = io.BytesIO()
        with zipfile.ZipFile(kosong, "w") as z:
            z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/'
                                            'wordprocessingml/2006/main"><w:body/></w:document>')
        with self.assertRaisesMessage(ValidationError, "Tidak ada tabel"):
            baca_tabel(SimpleUploadedFile("a.docx", kosong.getvalue()))


class PusatImporTest(TestCase):
    def setUp(self):
        self.s, self.p, self.rpl, self.tkj = siapkan_sekolah("alfa")
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)

    def kirim(self, kode, berkas, **data):
        return self.client.post(reverse("impor:jenis", args=[kode]), {"berkas": berkas, **data})

    def test_pusat_dan_template(self):
        r = self.client.get(reverse("impor:pusat"))
        for kode in ("pendaftaran-kolektif", "calon", "sekolah-asal", "perekrut", "jurusan", "tim"):
            self.assertContains(r, reverse("impor:jenis", args=[kode]))
            self.assertEqual(self.client.get(reverse("impor:jenis", args=[kode])).status_code, 200)
            r2 = self.client.get(reverse("impor:template", args=[kode, "xlsx"]))
            self.assertEqual(r2["Content-Type"], XLSX)
            r3 = self.client.get(reverse("impor:template", args=[kode, "docx"]))
            self.assertTrue(zipfile.is_zipfile(io.BytesIO(r3.content)))
        wb = load_workbook(io.BytesIO(self.client.get(reverse("impor:template", args=["pendaftaran-kolektif", "xlsx"])).content))
        isi = [c.value for row in wb["Petunjuk"].iter_rows() for c in row]
        self.assertIn("RPL", isi)
        self.assertEqual(self.client.get(reverse("impor:jenis", args=["tidak-ada"])).status_code, 404)

    def test_anggota_tidak_bisa_import_tim_atau_kolektif(self):
        self.client.logout()
        buat_user("panitia", Peran.ANGGOTA, self.s)
        self.client.login(username="panitia", password=PASSWORD)
        for kode in ("tim", "pendaftaran-kolektif", "jurusan"):
            self.assertEqual(self.client.get(reverse("impor:jenis", args=[kode])).status_code, 403)

    # ------------------------------------------------------------- pendaftaran kolektif

    def baris_kolektif(self, nama="Ani Rahma", jk="P", nisn="0012345678", wa="081211110001", jur="TKJ", setuju="ya",
                       kode="", asal=""):
        return [nama, jk, nisn, "", "Probolinggo", "17/05/2012", "Islam", "Dusun Krajan RT 1", "Karanganyar",
                "Paiton", "Probolinggo", asal, "2027", "Ayah", "Petani", "Ibu", "", "", wa, jur, "", "M", setuju, kode]

    def test_kolektif_mode_cek_tidak_menyimpan_lalu_simpan(self):
        sa = SekolahAsal.objects.create(sekolah=self.s, nama="MTs Mitra")
        prk = Perekrut.objects.create(periode=self.p, nama="Guru BK Mitra", kategori="guru_bk_mitra")
        berkas = lambda: xlsx(judul("pendaftaran-kolektif"), [  # noqa: E731
            self.baris_kolektif(),
            self.baris_kolektif("Budi Santoso", "L", "0012345679", "081211110002"),
            self.baris_kolektif("Cici", "X", "123", "08", "ZZZ", "tidak"),   # banyak salah
            self.baris_kolektif("Dodi Dobel", "L", "0012345678", "081211110003"),  # NISN dobel dalam berkas
        ], sheet="Pendaftar")
        opsi = {"asal_sekolah": sa.pk, "perekrut": prk.pk, "keterangan": "Surat MTs Mitra no. 7"}
        r = self.kirim("pendaftaran-kolektif", berkas(), uji="on", **opsi)
        h = r.context["hasil"]
        self.assertEqual((h.uji, h.dibuat, len(h.duplikat), len(h.galat)), (True, 2, 1, 1))
        self.assertFalse(Pendaftaran.objects.exists())
        self.assertFalse(Calon.objects.exists())
        galat = h.galat[0][1]
        for kata in ("jenis kelamin", "no. WA", "persetujuan orang tua belum", "ZZZ", "NISN"):
            self.assertIn(kata, galat)

        r = self.kirim("pendaftaran-kolektif", berkas(), **opsi)
        self.assertEqual(r.context["hasil"].dibuat, 2)
        ani = Pendaftaran.objects.get(nama_lengkap="Ani Rahma")
        self.assertEqual((ani.status, ani.asal_sekolah, ani.jurusan_pilihan_1, ani.no_wa_utama),
                         (StatusPendaftaran.MENUNGGU, "MTs Mitra", self.tkj, "6281211110001"))
        self.assertTrue(ani.no_pendaftaran.startswith("SPMB-2027-"))
        self.assertIn("Surat MTs Mitra", ani.catatan_panitia)
        self.assertEqual((ani.calon.status, ani.calon.perekrut), (StatusCalon.MENDAFTAR, prk))
        jejak = JejakReferensi.objects.get(calon=ani.calon)
        self.assertEqual(jejak.kanal, "kolektif")
        self.assertTrue(KlaimInsentif.objects.filter(calon=ani.calon, perekrut=prk).exists())
        # import ulang berkas yang sama: semua dilewati (sudah terdaftar)
        r = self.kirim("pendaftaran-kolektif", berkas(), **opsi)
        self.assertEqual((r.context["hasil"].dibuat, len(r.context["hasil"].duplikat)), (0, 3))

    def test_kolektif_kuota_penuh_dan_word(self):
        b = buat_docx("x", judul("pendaftaran-kolektif"), contoh=[
            self.baris_kolektif(n, jur="RPL", nisn=f"000000000{i}", wa=f"08120000000{i}", asal="MTs A")
            for i, n in enumerate(["Satu Uji", "Dua Uji", "Tiga Uji"], start=1)
        ], baris_kosong=3)
        r = self.kirim("pendaftaran-kolektif", SimpleUploadedFile("kolektif.docx", b))
        h = r.context["hasil"]
        self.assertEqual(h.dibuat, 2)  # kuota RPL = 2
        self.assertIn("kuota jurusan RPL sudah penuh", h.galat[0][1])

    def test_kolektif_tanpa_gelombang_dibuka(self):
        s2, p2, *_ = siapkan_sekolah("beta", gelombang_buka=False)
        buat_user("humas2", Peran.ADMIN_SEKOLAH, s2)
        self.client.login(username="humas2", password=PASSWORD)
        r = self.kirim("pendaftaran-kolektif", xlsx(judul("pendaftaran-kolektif"), [self.baris_kolektif()]))
        self.assertContains(r, "Tidak ada gelombang")

    # ------------------------------------------------------------- jenis lain

    def test_tim_dengan_sandi_otomatis(self):
        r = self.kirim("tim", xlsx(judul("tim"), [
            ["Budi Santoso", "Kajur RPL", "", "081233330001", "", "", ""],
            ["Siti Aminah", "Waka Kurikulum", "siti_kur", "", "", "anggota", "SandiAwal-2027"],
            ["Orang Lain", "", "humas", "", "", "", ""],          # username sudah dipakai
            ["Salah Peran", "", "", "", "", "presiden", ""],
        ]))
        h = r.context["hasil"]
        self.assertEqual((h.dibuat, len(h.duplikat), len(h.galat)), (2, 1, 1))
        budi = User.objects.get(username="budi_santoso")
        self.assertEqual((budi.profil.jabatan, budi.profil.peran, budi.profil.sekolah), ("Kajur RPL", Peran.ANGGOTA, self.s))
        sandi = next(n for _, n in h.catatan if "budi_santoso" in n).split("sandi: ")[1]
        self.assertTrue(budi.check_password(sandi))
        self.assertTrue(User.objects.get(username="siti_kur").check_password("SandiAwal-2027"))
        self.assertContains(r, "budi_santoso")
        self.assertContains(self.client.get(reverse("tim:list")), "Kajur RPL")

    def test_jurusan_perbarui_dan_kuota(self):
        r = self.kirim("jurusan", xlsx(judul("jurusan"), [
            ["rpl", "RPL Baru", "", "Lab lengkap; Mitra industri", "", "40", "", ""],
            ["DPB", "Desain dan Produksi Busana", "", "", "Desainer", "33", "", "ya"],
        ]))
        h = r.context["hasil"]
        self.assertEqual((h.dibuat, h.diperbarui), (1, 1))
        self.rpl.refresh_from_db()
        self.assertEqual((self.rpl.nama, self.rpl.keunggulan), ("RPL Baru", "Lab lengkap\nMitra industri"))
        self.assertEqual(KuotaJurusan.objects.get(periode=self.p, jurusan=self.rpl).kuota, 40)
        self.assertEqual(KuotaJurusan.objects.get(periode=self.p, jurusan__kode="DPB").kuota, 33)

    def test_sekolah_asal_dan_perekrut(self):
        SekolahAsal.objects.create(sekolah=self.s, nama="MTs Lama")
        h = self.kirim("sekolah-asal", xlsx(judul("sekolah-asal"), [
            ["MTs Lama", "", "", "Paiton", "", "Pak BK", "081244440001", "tinggi", ""],
            ["SMP Baru", "SMP", "", "Kraksaan", "", "", "nomor-salah", "", ""],
            ["SMP Baru 2", "smp", "", "", "", "", "", "", ""],
        ])).context["hasil"]
        self.assertEqual((h.dibuat, h.diperbarui, len(h.galat)), (1, 1, 1))
        lama = SekolahAsal.objects.get(nama="MTs Lama")
        self.assertEqual((lama.prioritas, lama.no_wa_kontak), ("tinggi", "6281244440001"))
        h = self.kirim("perekrut", xlsx(judul("perekrut"), [
            ["Ust. Ahmad", "alumni", "081255550001", ""], ["Bu Rina", "guru BK", "", ""],
            ["Ahmad Dobel", "", "0812-5555-0001", ""],
        ])).context["hasil"]
        self.assertEqual((h.dibuat, len(h.duplikat)), (2, 1))
        self.assertEqual(Perekrut.objects.get(nama="Bu Rina").kategori, "guru_bk_mitra")
        self.assertTrue(Perekrut.objects.get(nama="Ust. Ahmad").kode_ref)

    def test_calon_dari_csv_dengan_kode_perekrut_dan_isolasi_tenant(self):
        prk = Perekrut.objects.create(periode=self.p, nama="Alumni A")
        s2 = buat_sekolah("lain")
        prk_lain = Perekrut.objects.create(periode=buat_periode(s2), nama="Perekrut sekolah lain")
        buat_jurusan(s2, "RPL")
        isi = ";".join(judul("calon")) + "\n"
        isi += ";".join(["Ani", "P", "", "", "RPL", "", "", "081266660001", "", "", "", "", "", "", "ya", prk.kode_ref]) + "\n"
        isi += ";".join(["Budi", "L", "", "", "", "", "", "081266660002", "", "", "", "", "", "", "ya", prk_lain.kode_ref]) + "\n"
        h = self.kirim("calon", SimpleUploadedFile("calon.csv", isi.encode())).context["hasil"]
        self.assertEqual((h.dibuat, len(h.galat)), (1, 1))
        self.assertIn("kode perekrut", h.galat[0][1])
        ani = Calon.objects.get(nama="Ani")
        self.assertEqual((ani.perekrut, ani.sumber, ani.sekolah), (prk, prk.sumber, self.s))
        self.assertEqual(JejakReferensi.objects.get(calon=ani).kanal, "impor")

    def test_kolom_wajib_hilang(self):
        r = self.kirim("perekrut", xlsx(["Kategori"], [["alumni"]]))
        self.assertContains(r, "Kolom wajib tidak ditemukan")
        self.assertEqual(Jurusan.objects.for_sekolah(self.s).count(), 2)


class SimpanTanpaUnggahUlangTest(TestCase):
    def setUp(self):
        self.s, self.p, *_ = siapkan_sekolah("alfa")
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)

    def test_cek_lalu_simpan_sekarang(self):
        url = reverse("impor:jenis", args=["tim"])
        berkas = xlsx(judul("tim"), [["Guru Satu", "Kajur RPL", "", "", "", "", "", "ya"],
                                      ["Guru Dua", "Waka Kurikulum", "", "", "", "", "", ""]])
        r = self.client.post(url, {"berkas": berkas, "uji": "on"})
        token = r.context["token_simpan"]
        self.assertTrue(token)
        self.assertContains(r, "Simpan sekarang (2 data)")
        self.assertFalse(User.objects.filter(username="guru_satu").exists())
        r = self.client.post(url, {"simpan_token": token})
        self.assertEqual(r.context["hasil"].dibuat, 2)
        self.assertContains(r, "guru_satu")  # sandi awal ditampilkan sekali
        self.assertTrue(User.objects.get(username="guru_satu").profil.wajib_rekrut)
        # token sekali pakai
        r = self.client.post(url, {"simpan_token": token}, follow=True)
        self.assertContains(r, "sudah tidak tersedia")
        self.assertEqual(User.objects.filter(username__startswith="guru_").count(), 2)

    def test_opsi_ikut_tersimpan(self):
        prk = Perekrut.objects.create(periode=self.p, nama="Guru BK Mitra")
        url = reverse("impor:jenis", args=["calon"])
        berkas = xlsx(judul("calon"), [["Ani", "P", "", "", "", "", "", "081266660001", "", "", "", "", "", "", "ya", ""]])
        token = self.client.post(url, {"berkas": berkas, "uji": "on", "sumber": prk.sumber.pk}).context["token_simpan"]
        self.client.post(url, {"simpan_token": token})
        self.assertEqual(Calon.objects.get(nama="Ani").sumber, prk.sumber)
