import datetime
import io
import pathlib

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.akun.models import Peran
from apps.calon.models import Calon, StatusCalon
from apps.core.testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user
from apps.promosi.tests import buat_calon, buat_sumber
from apps.referensi.tests import buat_perekrut
from apps.sekolah.models import Gelombang, KuotaJurusan

from . import layanan
from .models import BerkasPendaftaran, Pendaftaran, StatusPendaftaran

HARI_INI = timezone.localdate


def pdf(nama="kk.pdf"):
    return SimpleUploadedFile(nama, b"%PDF-1.4\n%uji\n", content_type="application/pdf")


def gambar(nama="foto.jpg", fmt="JPEG"):
    buf = io.BytesIO()
    Image.new("RGB", (30, 40), "blue").save(buf, fmt)
    return SimpleUploadedFile(nama, buf.getvalue(), content_type=f"image/{fmt.lower()}")


def siapkan_sekolah(slug="alfa", gelombang_buka=True):
    s = buat_sekolah(slug, nama=f"SMK {slug.title()}", no_wa_humas="081299990000")
    p = buat_periode(s, tgl_selesai=datetime.date(2027, 7, 31))
    rpl = buat_jurusan(s, "RPL")
    tkj = buat_jurusan(s, "TKJ", "Teknik Komputer dan Jaringan")
    KuotaJurusan.objects.create(periode=p, jurusan=rpl, kuota=2)
    KuotaJurusan.objects.create(periode=p, jurusan=tkj, kuota=30)
    if gelombang_buka:
        Gelombang.objects.create(periode=p, nama="Gelombang 1", tgl_buka=HARI_INI() - datetime.timedelta(days=5),
                                 tgl_tutup=HARI_INI() + datetime.timedelta(days=30), biaya_pendaftaran=150000)
    return s, p, rpl, tkj


def buat_pendaftaran(periode, nama="Ahmad Fauzi", status=StatusPendaftaran.DRAFT, berkas=True, **kw):
    data = dict(nama_lengkap=nama, jenis_kelamin="L", tempat_lahir="Probolinggo", tanggal_lahir=datetime.date(2012, 5, 17),
                alamat_lengkap="Jl. Uji 1", desa="Desa", kecamatan="Kec", kabupaten="Kab", asal_sekolah="MTs A",
                nama_ayah="Ayah", no_wa_utama="6281234567890", persetujuan_data=True,
                jurusan_pilihan_1=periode.sekolah.jurusan_set.first(), status=status)
    data.update(kw)
    p = Pendaftaran.objects.create(periode=periode, **data)
    if berkas:
        for jenis, f in (("kk", pdf()), ("akta", pdf("akta.pdf")), ("foto", gambar())):
            BerkasPendaftaran.objects.create(pendaftaran=p, jenis=jenis, file=f, nama_asli=f.name)
    return p


DATA_SISWA = {"nama_lengkap": "Ahmad Fauzi", "jenis_kelamin": "L", "tempat_lahir": "Probolinggo",
              "tanggal_lahir": "2012-05-17", "agama": "Islam", "anak_ke": 1, "asal_sekolah": "MTs A",
              "tahun_lulus": 2027, "alamat_lengkap": "Jl. Mawar 1 RT 01/02", "desa": "Karanganyar",
              "kecamatan": "Kecamatan Uji", "kabupaten": "Kabupaten Uji", "nisn": "0123456789", "nik": ""}
DATA_WALI = {"nama_ayah": "Bapak Fauzi", "pekerjaan_ayah": "Petani", "penghasilan_ayah": "1-2jt",
             "nama_ibu": "Ibu Fauzi", "no_wa_utama": "0812-3456-7890", "persetujuan_data": "on"}


class LayananTest(TestCase):
    def setUp(self):
        self.s, self.p, self.rpl, self.tkj = siapkan_sekolah()

    def test_validasi_berkas_cek_isi(self):
        layanan.validasi_berkas(pdf())
        layanan.validasi_berkas(gambar("a.png", "PNG"))
        for f, pesan in ((SimpleUploadedFile("x.pdf", b"MZ bukan pdf"), "tidak sesuai"),
                         (SimpleUploadedFile("x.exe", b"MZ"), "JPG, PNG, atau PDF"),
                         (SimpleUploadedFile("x.pdf", b"%PDF" + b"0" * (2 * 1024 * 1024)), "2 MB")):
            with self.subTest(nama=f.name), self.assertRaisesMessage(ValidationError, pesan):
                layanan.validasi_berkas(f)

    def test_nomor_berurutan_per_sekolah(self):
        self.assertEqual(layanan.nomor_berikutnya(self.p), "SPMB-2027-0001")
        buat_pendaftaran(self.p, no_pendaftaran="SPMB-2027-0009", status="menunggu_verifikasi", berkas=False)
        self.assertEqual(layanan.nomor_berikutnya(self.p), "SPMB-2027-0010")
        _, p_lain, *_ = siapkan_sekolah("beta")
        self.assertEqual(layanan.nomor_berikutnya(p_lain), "SPMB-2027-0001")

    def test_kuota_hanya_hitung_pendaftar_aktif(self):
        buat_pendaftaran(self.p, "A", status="menunggu_verifikasi", berkas=False)
        buat_pendaftaran(self.p, "B", status="diterima", berkas=False, jurusan_diterima=self.tkj)
        buat_pendaftaran(self.p, "C", status="ditolak", berkas=False)
        buat_pendaftaran(self.p, "D", status="draft", berkas=False)
        k = {x["jurusan"].kode: x for x in layanan.kuota_jurusan(self.p)}
        self.assertEqual((k["RPL"]["terisi"], k["RPL"]["sisa"], k["RPL"]["penuh"]), (1, 1, False))
        self.assertEqual(k["TKJ"]["terisi"], 1)  # B dihitung di jurusan diterima
        buat_pendaftaran(self.p, "E", status="terverifikasi", berkas=False)
        k = {x["jurusan"].kode: x for x in layanan.kuota_jurusan(self.p)}
        self.assertTrue(k["RPL"]["penuh"])

    def test_alur_status_dan_sinkron_calon(self):
        petugas = buat_user("panitia", Peran.ANGGOTA, self.s)
        p = layanan.kirim_pendaftaran(buat_pendaftaran(self.p))
        self.assertEqual((p.status, p.no_pendaftaran, p.calon.status), ("menunggu_verifikasi", "SPMB-2027-0001", "mendaftar"))
        with self.assertRaisesMessage(ValidationError, "Tandai valid dulu"):
            layanan.ubah_status_pendaftaran(p, "terverifikasi", petugas)
        p.berkas.update(status_verifikasi="valid")
        layanan.ubah_status_pendaftaran(p, "terverifikasi", petugas)
        with self.assertRaisesMessage(ValidationError, "tidak bisa diubah"):
            layanan.ubah_status_pendaftaran(p, "daftar_ulang", petugas)
        layanan.ubah_status_pendaftaran(p, "diterima", petugas)
        self.assertEqual(p.jurusan_diterima, self.rpl)  # default pilihan 1
        layanan.ubah_status_pendaftaran(p, "daftar_ulang", petugas)
        p.calon.refresh_from_db()
        self.assertEqual((p.tgl_daftar_ulang, p.calon.status), (HARI_INI(), StatusCalon.DAFTAR_ULANG))
        layanan.ubah_status_pendaftaran(p, "diterima", petugas)  # koreksi
        p.calon.refresh_from_db()
        self.assertEqual((p.tgl_daftar_ulang, p.calon.status), (None, StatusCalon.MENDAFTAR))
        layanan.ubah_status_pendaftaran(p, "mengundurkan_diri", petugas, catatan="Pindah kota")
        p.calon.refresh_from_db()
        self.assertEqual(p.calon.status, StatusCalon.TIDAK_TERTARIK)
        r = p.riwayat_status.first()
        self.assertEqual((r.status_lama, r.status_baru, r.petugas, r.catatan),
                         ("diterima", "mengundurkan_diri", petugas, "Pindah kota"))
        self.assertEqual(p.riwayat_status.count(), 6)

    def test_kirim_memakai_calon_lama_dan_menolak_daftar_dua_kali(self):
        lama = buat_calon(self.p, "Ahmad Fauzi", "081234567890")
        p = layanan.kirim_pendaftaran(buat_pendaftaran(self.p))
        self.assertEqual(p.calon, lama)
        self.assertEqual(Calon.objects.count(), 1)
        kedua = buat_pendaftaran(self.p, "Ahmad Fauzy")
        with self.assertRaisesMessage(ValidationError, "sudah terdaftar dengan nomor SPMB-2027-0001"):
            layanan.kirim_pendaftaran(kedua)


class WizardPublikTest(TestCase):
    def setUp(self):
        cache.clear()
        self.s, self.p, self.rpl, self.tkj = siapkan_sekolah()
        self.sumber = buat_sumber(self.p, nama="Brosur Gel 1")
        self.perekrut = buat_perekrut(self.p)

    def url(self, n):
        return reverse("publik:daftar_langkah", args=["alfa", n])

    def isi_sampai_langkah_5(self, client=None):
        c = client or self.client
        self.assertRedirects(c.post(self.url(1), DATA_SISWA), self.url(2))
        self.assertRedirects(c.post(self.url(2), DATA_WALI), self.url(3))
        self.assertRedirects(c.post(self.url(3), {"jurusan_pilihan_1": self.rpl.pk, "jurusan_pilihan_2": self.tkj.pk,
                                                  "ukuran_seragam": "M"}), self.url(4))
        r = c.post(self.url(4), {"kk": pdf(), "akta": gambar("akta.png", "PNG"), "foto": gambar()})
        self.assertRedirects(r, self.url(5))

    def test_alur_lengkap(self):
        r = self.client.get(reverse("publik:daftar", args=["alfa"]) + f"?src={self.sumber.kode_unik}&ref={self.perekrut.kode_ref}")
        self.assertContains(r, "Gelombang 1 dibuka")
        self.assertContains(r, "Kartu Keluarga, Akta kelahiran, Pas foto")
        self.isi_sampai_langkah_5()
        p = Pendaftaran.objects.get()
        self.assertEqual((p.status, p.sekolah, p.no_wa_utama, p.kode_src), ("draft", self.s, "6281234567890", self.sumber.kode_unik))
        r = self.client.get(self.url(5))
        self.assertContains(r, "Ahmad Fauzi")
        self.assertNotContains(r, "Belum bisa dikirim")

        r = self.client.post(self.url(5))
        self.assertRedirects(r, reverse("publik:daftar_selesai", args=["alfa", "SPMB-2027-0001"]))
        p.refresh_from_db()
        self.assertEqual((p.status, p.gelombang.nama), ("menunggu_verifikasi", "Gelombang 1"))
        self.assertEqual((p.calon.sumber, p.calon.perekrut, p.calon.status), (self.sumber, self.perekrut, "mendaftar"))
        self.assertContains(self.client.get(r.url), "SPMB-2027-0001")
        kartu = self.client.get(reverse("publik:kartu", args=["alfa", "SPMB-2027-0001"]))
        self.assertContains(kartu, "Ahmad Fauzi")
        self.assertContains(kartu, "data:image/jpeg;base64,")  # pas foto disisipkan, bukan URL publik
        # draft dibersihkan: membuka langkah 2 lagi kembali ke langkah 1
        self.assertRedirects(self.client.get(self.url(2)), self.url(1))

    def test_berkas_disimpan_di_luar_folder_publik(self):
        self.isi_sampai_langkah_5()
        b = BerkasPendaftaran.objects.first()
        path = pathlib.Path(b.file.path).resolve()
        self.assertTrue(str(path).startswith(str(pathlib.Path(settings.PRIVATE_MEDIA_ROOT).resolve())))
        self.assertFalse(str(path).startswith(str(pathlib.Path(settings.MEDIA_ROOT).resolve())))
        with self.assertRaises(ValueError):
            b.file.url  # tidak punya URL publik
        r = self.client.get(reverse("publik:daftar_berkas", args=["alfa", b.pk]))
        self.assertEqual((r.status_code, r["X-Content-Type-Options"]), (200, "nosniff"))
        self.assertEqual(Client().get(reverse("publik:daftar_berkas", args=["alfa", b.pk])).status_code, 404)

    def test_tidak_bisa_lompat_langkah(self):
        self.assertRedirects(self.client.get(self.url(3)), self.url(1))
        self.client.post(self.url(1), DATA_SISWA)
        self.assertRedirects(self.client.get(self.url(4)), self.url(2))

    def test_validasi_langkah(self):
        r = self.client.post(self.url(1), {**DATA_SISWA, "nisn": "123", "tanggal_lahir": "2024-01-01"})
        self.assertContains(r, "NISN terdiri dari 10 angka")
        self.assertContains(r, "Tanggal lahir tidak wajar")
        self.client.post(self.url(1), DATA_SISWA)
        r = self.client.post(self.url(2), {**DATA_WALI, "persetujuan_data": "", "nama_ayah": "", "nama_ibu": ""})
        self.assertContains(r, "Persetujuan orang tua/wali wajib")
        self.assertContains(r, "minimal satu nama")
        self.client.post(self.url(2), DATA_WALI)
        r = self.client.post(self.url(3), {"jurusan_pilihan_1": self.rpl.pk, "jurusan_pilihan_2": self.rpl.pk})
        self.assertContains(r, "harus berbeda")
        lain = buat_jurusan(buat_sekolah("beta"), "XXX")
        r = self.client.post(self.url(3), {"jurusan_pilihan_1": lain.pk})
        self.assertEqual(r.status_code, 200)  # jurusan sekolah lain tidak valid

    def test_tidak_bisa_kirim_tanpa_berkas_wajib(self):
        self.client.post(self.url(1), DATA_SISWA)
        self.client.post(self.url(2), DATA_WALI)
        self.client.post(self.url(3), {"jurusan_pilihan_1": self.rpl.pk})
        self.client.post(self.url(4), {"kk": pdf()})
        r = self.client.get(self.url(5))
        self.assertContains(r, "Akta kelahiran, Pas foto")
        r = self.client.post(self.url(5))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Pendaftaran.objects.get().status, "draft")

    def test_unggah_ulang_mengganti_berkas(self):
        self.isi_sampai_langkah_5()
        lama = BerkasPendaftaran.objects.get(jenis="kk")
        path_lama = lama.file.path
        self.client.post(self.url(4), {"kk": pdf("kk-baru.pdf"), "unggah": "1"})
        self.assertEqual(BerkasPendaftaran.objects.filter(jenis="kk").count(), 1)
        self.assertEqual(BerkasPendaftaran.objects.get(jenis="kk").nama_asli, "kk-baru.pdf")
        self.assertFalse(pathlib.Path(path_lama).exists())

    def test_draft_dilanjutkan_dari_perangkat_lain(self):
        r = self.client.post(self.url(1), {**DATA_SISWA, "simpan_nanti": "1"})
        self.assertContains(r, "Draft tersimpan")
        p = Pendaftaran.objects.get()
        hp_lain = Client()
        r = hp_lain.get(reverse("publik:daftar_lanjut", args=["alfa", p.token_draft]))
        self.assertRedirects(r, self.url(2))
        self.isi_sampai_langkah_5_dari_2(hp_lain)
        hp_lain.post(self.url(5))
        # link draft setelah dikirim → diarahkan ke cek status
        r = Client().get(reverse("publik:daftar_lanjut", args=["alfa", p.token_draft]))
        self.assertRedirects(r, reverse("publik:cek_status", args=["alfa"]))
        self.assertEqual(Client().get(reverse("publik:daftar_lanjut", args=["alfa", "ngawur"])).status_code, 404)

    def isi_sampai_langkah_5_dari_2(self, c):
        c.post(self.url(2), DATA_WALI)
        c.post(self.url(3), {"jurusan_pilihan_1": self.rpl.pk})
        c.post(self.url(4), {"kk": pdf(), "akta": pdf(), "foto": gambar()})

    def test_ditutup_bila_tidak_ada_gelombang_dibuka(self):
        s, *_ = siapkan_sekolah("beta", gelombang_buka=False)
        self.assertContains(self.client.get(reverse("publik:daftar", args=["beta"])), "sedang ditutup")
        r = self.client.post(reverse("publik:daftar_langkah", args=["beta", 1]), DATA_SISWA)
        self.assertRedirects(r, reverse("publik:daftar", args=["beta"]))
        self.assertFalse(Pendaftaran.objects.filter(sekolah=s).exists())

    def test_nomor_kedua_berurutan(self):
        self.isi_sampai_langkah_5()
        self.client.post(self.url(5))
        c = Client()
        c.post(self.url(1), {**DATA_SISWA, "nama_lengkap": "Siti Aminah", "jenis_kelamin": "P", "nisn": "0123456780"})
        self.isi_sampai_langkah_5_dari_2(c)
        c.post(self.url(5))
        self.assertEqual(sorted(Pendaftaran.objects.values_list("no_pendaftaran", flat=True)),
                         ["SPMB-2027-0001", "SPMB-2027-0002"])


class CekStatusDanKartuTest(TestCase):
    def setUp(self):
        cache.clear()
        self.s, self.p, *_ = siapkan_sekolah()
        self.daftar = layanan.kirim_pendaftaran(buat_pendaftaran(self.p))
        self.url = reverse("publik:cek_status", args=["alfa"])

    def test_cek_status(self):
        r = self.client.post(self.url, {"no_pendaftaran": "spmb-2027-0001 ", "tanggal_lahir": "2012-05-17"})
        self.assertContains(r, "Menunggu verifikasi")
        self.assertContains(r, "Ahmad Fauzi")
        r = Client().post(self.url, {"no_pendaftaran": "SPMB-2027-0001", "tanggal_lahir": "2012-05-18"})
        self.assertContains(r, "Data tidak ditemukan")
        self.assertNotContains(r, "Ahmad Fauzi")

    def test_draft_tidak_bisa_dicek(self):
        buat_pendaftaran(self.p, "Draft", no_pendaftaran="", berkas=False)
        r = self.client.post(self.url, {"no_pendaftaran": "", "tanggal_lahir": "2012-05-17"})
        self.assertNotContains(r, "Draft (belum dikirim)")

    def test_kartu_butuh_akses(self):
        kartu = reverse("publik:kartu", args=["alfa", "SPMB-2027-0001"])
        self.assertRedirects(self.client.get(kartu), self.url)
        self.client.post(self.url, {"no_pendaftaran": "SPMB-2027-0001", "tanggal_lahir": "2012-05-17"})
        r = self.client.get(kartu)
        self.assertContains(r, "SPMB-2027-0001")
        self.assertContains(r, "data:image/png;base64,")  # QR verifikasi

    def test_rate_limit(self):
        for _ in range(20):
            self.client.post(self.url, {"no_pendaftaran": "X", "tanggal_lahir": "2012-01-01"})
        r = self.client.post(self.url, {"no_pendaftaran": "SPMB-2027-0001", "tanggal_lahir": "2012-05-17"})
        self.assertEqual(r.status_code, 429)


class PanelPendaftaranTest(TestCase):
    def setUp(self):
        self.s, self.p, self.rpl, self.tkj = siapkan_sekolah()
        self.daftar = layanan.kirim_pendaftaran(buat_pendaftaran(self.p))
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)

    def test_daftar_dan_detail(self):
        buat_pendaftaran(self.p, "Masih Draft", berkas=False)
        r = self.client.get(reverse("pendaftaran:list"))
        self.assertContains(r, "Ahmad Fauzi")
        self.assertNotContains(r, "Masih Draft")  # draft tidak tampil default
        self.assertContains(self.client.get(reverse("pendaftaran:list") + "?status=draft"), "Masih Draft")
        r = self.client.get(reverse("pendaftaran:detail", args=[self.daftar.pk]))
        self.assertContains(r, "SPMB-2027-0001")
        buka = reverse("notifikasi:buka", args=["pendaftaran_status", self.daftar.pk])
        self.assertContains(r, buka)
        url = self.client.get(buka).url
        self.assertTrue(url.startswith("https://wa.me/6281234567890?text="))
        self.assertIn("SPMB-2027-0001", url)

    def test_verifikasi_berkas_lalu_ubah_status(self):
        for b in self.daftar.berkas.all():
            r = self.client.post(reverse("pendaftaran:verifikasi_berkas", args=[b.pk]),
                                 {"status_verifikasi": "valid"}, HTTP_HX_REQUEST="true")
            self.assertContains(r, "Valid")
        r = self.client.post(reverse("pendaftaran:ubah_status", args=[self.daftar.pk]),
                             {"status": "terverifikasi", "catatan": "OK"})
        self.assertRedirects(r, reverse("pendaftaran:detail", args=[self.daftar.pk]))
        self.client.post(reverse("pendaftaran:ubah_status", args=[self.daftar.pk]),
                         {"status": "diterima", "jurusan_diterima": self.tkj.pk, "pesan_untuk_pendaftar": "Selamat!"})
        self.daftar.refresh_from_db()
        self.assertEqual((self.daftar.status, self.daftar.jurusan_diterima, self.daftar.pesan_untuk_pendaftar),
                         ("diterima", self.tkj, "Selamat!"))
        self.assertEqual(self.daftar.riwayat_status.first().petugas, self.humas)
        r = self.client.get(reverse("pendaftaran:detail", args=[self.daftar.pk]))
        self.assertIn("DITERIMA", r.context["link_wa_status"].replace("%2A", "*").replace("%20", " "))

    def test_status_ilegal_ditolak(self):
        r = self.client.post(reverse("pendaftaran:ubah_status", args=[self.daftar.pk]), {"status": "daftar_ulang"},
                             follow=True)
        self.assertContains(r, "Pilihan status tidak valid")
        self.daftar.refresh_from_db()
        self.assertEqual(self.daftar.status, "menunggu_verifikasi")

    def test_berkas_ditolak_dan_wa_perbaikan(self):
        b = self.daftar.berkas.get(jenis="foto")
        self.client.post(reverse("pendaftaran:verifikasi_berkas", args=[b.pk]),
                         {"status_verifikasi": "ditolak", "catatan": "buram"})
        r = self.client.get(reverse("pendaftaran:detail", args=[self.daftar.pk]))
        self.assertIn("buram", r.context["link_wa_berkas"])

    def test_buka_berkas_dan_qr_cari(self):
        b = self.daftar.berkas.get(jenis="kk")
        r = self.client.get(reverse("pendaftaran:berkas", args=[b.pk]))
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertEqual(b"".join(r.streaming_content)[:4], b"%PDF")
        self.assertRedirects(self.client.get(reverse("pendaftaran:cari") + "?no=spmb-2027-0001"),
                             reverse("pendaftaran:detail", args=[self.daftar.pk]))
        r = self.client.get(reverse("pendaftaran:kartu", args=[self.daftar.pk]))
        self.assertContains(r, "Kartu Pendaftaran")

    def test_berkas_tamu_dialihkan_login(self):
        self.client.logout()
        b = self.daftar.berkas.first()
        r = self.client.get(reverse("pendaftaran:berkas", args=[b.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("akun:masuk"), r.url)


class IsolasiDanHakAksesPendaftaranTest(TestCase):
    def setUp(self):
        cache.clear()
        self.a, self.pa, *_ = siapkan_sekolah("a")
        self.b, self.pb, *_ = siapkan_sekolah("b")
        self.daftar_b = layanan.kirim_pendaftaran(buat_pendaftaran(self.pb, "Pendaftar Rahasia Beta"))
        layanan.kirim_pendaftaran(buat_pendaftaran(self.pa, "Pendaftar Alfa"))

    def test_isolasi(self):
        buat_user("humas_a", Peran.ADMIN_SEKOLAH, self.a)
        self.client.login(username="humas_a", password=PASSWORD)
        r = self.client.get(reverse("pendaftaran:list"))
        self.assertContains(r, "Pendaftar Alfa")
        self.assertNotContains(r, "Pendaftar Rahasia Beta")
        berkas_b = self.daftar_b.berkas.first()
        for url in (reverse("pendaftaran:detail", args=[self.daftar_b.pk]),
                    reverse("pendaftaran:kartu", args=[self.daftar_b.pk]),
                    reverse("pendaftaran:berkas", args=[berkas_b.pk])):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(reverse("pendaftaran:ubah_status", args=[self.daftar_b.pk]),
                                          {"status": "ditolak"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("pendaftaran:verifikasi_berkas", args=[berkas_b.pk]),
                                          {"status_verifikasi": "valid"}).status_code, 404)
        # nomor sama (SPMB-2027-0001) di sekolah lain tidak tertukar
        self.assertNotEqual(self.client.get(reverse("pendaftaran:cari") + "?no=SPMB-2027-0001").url,
                            reverse("pendaftaran:detail", args=[self.daftar_b.pk]))
        # cek status publik lewat slug sekolah lain tidak menemukan pendaftar B
        r = Client().post(reverse("publik:cek_status", args=["a"]),
                          {"no_pendaftaran": "SPMB-2027-0001", "tanggal_lahir": "2012-05-17"})
        self.assertNotContains(r, "Pendaftar Rahasia Beta")

    def test_hak_akses_peran(self):
        buat_user("panitia", Peran.ANGGOTA, self.b)
        self.client.login(username="panitia", password=PASSWORD)
        b = self.daftar_b.berkas.first()
        self.assertEqual(self.client.post(reverse("pendaftaran:verifikasi_berkas", args=[b.pk]),
                                          {"status_verifikasi": "valid"}).status_code, 302)
        self.assertEqual(self.client.post(reverse("pendaftaran:ubah_status", args=[self.daftar_b.pk]),
                                          {"status": "ditolak"}).status_code, 302)
        self.assertEqual(self.client.post(reverse("pendaftaran:hapus", args=[self.daftar_b.pk])).status_code, 403)
        self.client.logout()
        buat_user("kepsek", Peran.KEPALA_SEKOLAH, self.b)
        self.client.login(username="kepsek", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("pendaftaran:detail", args=[self.daftar_b.pk])).status_code, 200)
        self.assertEqual(self.client.post(reverse("pendaftaran:ubah_status", args=[self.daftar_b.pk]),
                                          {"status": "menunggu_verifikasi"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("pendaftaran:verifikasi_berkas", args=[b.pk]),
                                          {"status_verifikasi": "valid"}).status_code, 403)


class SmokePendaftaranTest(TestCase):
    def test_halaman_render(self):
        s, p, *_ = siapkan_sekolah()
        d = layanan.kirim_pendaftaran(buat_pendaftaran(p))
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        for url in [reverse("pendaftaran:list"), reverse("pendaftaran:detail", args=[d.pk]),
                    reverse("pendaftaran:hapus", args=[d.pk]), reverse("publik:daftar", args=[s.slug]),
                    reverse("publik:daftar_langkah", args=[s.slug, 1]), reverse("publik:cek_status", args=[s.slug]),
                    f"/s/{s.slug}/", reverse("core:beranda")]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(self.client.get(f"/s/{s.slug}/"), "Daftar Online Sekarang")
