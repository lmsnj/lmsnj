import datetime

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.akun.models import Peran
from apps.core.testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user
from apps.sekolah.models import Gelombang, Jurusan

from .layanan import perpanjang, tambah_bulan_tanggal
from .models import PerpanjanganLangganan

HARI_INI = timezone.localdate
D = datetime.date


def habiskan(s):
    s.tgl_berakhir_langganan = HARI_INI() - datetime.timedelta(days=1)
    s.save()


class TanggalTest(SimpleTestCase):
    def test_tambah_bulan(self):
        self.assertEqual(tambah_bulan_tanggal(D(2027, 1, 31), 1), D(2027, 2, 28))
        self.assertEqual(tambah_bulan_tanggal(D(2027, 11, 15), 3), D(2028, 2, 15))


class StatusLanggananTest(TestCase):
    def test_trial_otomatis_30_hari_lalu_habis(self):
        s = buat_sekolah()
        self.assertEqual((s.status_efektif, s.sisa_hari_langganan), ("trial", 30))
        habiskan(s)
        self.assertEqual(s.status_efektif, "habis")
        self.assertTrue(s.is_hanya_baca)
        s.status_langganan = "nonaktif"
        self.assertEqual(s.status_efektif, "nonaktif")

    def test_perpanjang(self):
        s = buat_sekolah()
        r = perpanjang(s, 12, 1500000)  # dari trial → mulai hari ini
        self.assertEqual((r.mulai, s.status_langganan), (HARI_INI(), "aktif"))
        self.assertEqual(r.berakhir, tambah_bulan_tanggal(HARI_INI(), 12) - datetime.timedelta(days=1))
        r2 = perpanjang(s, 1)  # masih aktif → disambung
        self.assertEqual(r2.mulai, r.berakhir + datetime.timedelta(days=1))
        self.assertEqual(s.tgl_berakhir_langganan, r2.berakhir)
        habiskan(s)
        s.refresh_from_db()
        self.assertEqual(perpanjang(s, 1).mulai, HARI_INI())  # habis → mulai hari ini


class HanyaBacaTest(TestCase):
    def setUp(self):
        self.s = buat_sekolah()
        self.j = buat_jurusan(self.s)
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)

    def test_habis_menolak_perubahan_tapi_boleh_lihat(self):
        habiskan(self.s)
        r = self.client.get(reverse("sekolah:jurusan_list"))
        self.assertContains(r, "mode hanya-baca")
        r = self.client.post(reverse("sekolah:jurusan_ubah", args=[self.j.pk]), {"kode": "X", "nama": "Diubah"},
                             follow=True)
        self.assertContains(r, "Langganan sekolah sudah habis")
        self.j.refresh_from_db()
        self.assertNotEqual(self.j.nama, "Diubah")
        r = self.client.post(reverse("sekolah:jurusan_hapus", args=[self.j.pk]), HTTP_HX_REQUEST="true")
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Jurusan.objects.filter(pk=self.j.pk).exists())
        # logout tetap bisa
        self.assertEqual(self.client.post(reverse("akun:keluar")).status_code, 302)

    def test_aktif_tidak_dibatasi_dan_banner_trial(self):
        self.assertContains(self.client.get(reverse("core:beranda")), "Masa trial: sisa")
        r = self.client.post(reverse("sekolah:jurusan_ubah", args=[self.j.pk]),
                             {"kode": "RPL", "nama": "Diubah", "urutan": 0, "is_aktif": "on"})
        self.assertEqual(r.status_code, 302)
        self.j.refresh_from_db()
        self.assertEqual(self.j.nama, "Diubah")

    def test_super_admin_tetap_bisa_mengubah(self):
        habiskan(self.s)
        buat_user("cv", Peran.SUPER_ADMIN)
        self.client.login(username="cv", password=PASSWORD)
        self.client.post(reverse("sekolah:sekolah_pilih"), {"sekolah_id": self.s.pk})
        self.client.post(reverse("sekolah:jurusan_ubah", args=[self.j.pk]),
                         {"kode": "RPL", "nama": "Oleh CV", "urutan": 0, "is_aktif": "on"})
        self.j.refresh_from_db()
        self.assertEqual(self.j.nama, "Oleh CV")


class FormPublikTest(TestCase):
    def setUp(self):
        cache.clear()
        self.s = buat_sekolah("alfa")
        p = buat_periode(self.s)
        Gelombang.objects.create(periode=p, nama="G1", tgl_buka=HARI_INI() - datetime.timedelta(days=1),
                                 tgl_tutup=HARI_INI() + datetime.timedelta(days=10))

    def test_habis_tetap_menerima_nonaktif_menutup(self):
        habiskan(self.s)
        self.assertNotContains(self.client.get(reverse("publik:minat", args=["alfa"])), "belum dibuka")
        self.assertNotContains(self.client.get(reverse("publik:daftar", args=["alfa"])), "sedang ditutup")
        self.s.status_langganan = "nonaktif"
        self.s.save()
        self.assertContains(self.client.get(reverse("publik:minat", args=["alfa"])), "belum dibuka")
        self.assertContains(self.client.get(reverse("publik:daftar", args=["alfa"])), "sedang ditutup")
        self.assertEqual(self.client.get("/s/alfa/").status_code, 200)  # halaman promosi tetap tampil


class SuperAdminLanggananTest(TestCase):
    def setUp(self):
        self.s = buat_sekolah("alfa", nama="SMK Alfa")

    def test_halaman_super_admin(self):
        buat_user("cv", Peran.SUPER_ADMIN)
        self.client.login(username="cv", password=PASSWORD)
        self.assertContains(self.client.get(reverse("langganan:daftar")), "SMK Alfa")
        r = self.client.post(reverse("langganan:perpanjang", args=[self.s.pk]),
                             {"jumlah_bulan": 12, "nominal": 2400000, "catatan": "INV-001"})
        self.assertRedirects(r, reverse("langganan:daftar"))
        self.s.refresh_from_db()
        self.assertEqual(self.s.status_efektif, "aktif")
        self.assertEqual(PerpanjanganLangganan.objects.get().catatan, "INV-001")
        self.client.post(reverse("langganan:ubah_status", args=[self.s.pk, "nonaktifkan"]))
        self.s.refresh_from_db()
        self.assertEqual(self.s.status_efektif, "nonaktif")
        self.client.post(reverse("langganan:ubah_status", args=[self.s.pk, "aktifkan"]))
        self.s.refresh_from_db()
        self.assertEqual(self.s.status_efektif, "aktif")

    def test_bukan_super_admin_ditolak(self):
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("langganan:daftar")).status_code, 403)
        self.assertEqual(self.client.post(reverse("langganan:perpanjang", args=[self.s.pk]),
                                          {"jumlah_bulan": 12, "nominal": 0}).status_code, 403)
