import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.akun.models import Peran
from apps.core.testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user

from .models import Gelombang, Jurusan, KuotaJurusan, PeriodeRekrutmen, Sekolah


class ModelPeriodeTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah()

    def test_kebutuhan_calon_sesuai_spec(self):
        # 200 / (0,35 × 0,85) = 672,27 → dibulatkan ke atas 673
        p = buat_periode(self.sekolah, target_total=200)
        self.assertEqual(p.kebutuhan_calon, 673)

    def test_kebutuhan_calon_nol_jika_target_nol(self):
        p = buat_periode(self.sekolah, target_total=0)
        self.assertEqual(p.kebutuhan_calon, 0)

    def test_hanya_satu_periode_aktif_per_sekolah(self):
        p1 = buat_periode(self.sekolah, nama="SPMB 2026/2027", aktif=True)
        p2 = buat_periode(self.sekolah, nama="SPMB 2027/2028", aktif=True)
        p1.refresh_from_db()
        self.assertFalse(p1.is_aktif)
        self.assertTrue(p2.is_aktif)
        self.assertEqual(self.sekolah.periode_aktif, p2)

    def test_periode_aktif_sekolah_lain_tidak_terpengaruh(self):
        lain = buat_sekolah("sekolah-b")
        pa = buat_periode(self.sekolah, aktif=True)
        pb = buat_periode(lain, aktif=True)
        pa.refresh_from_db()
        self.assertTrue(pa.is_aktif)
        self.assertTrue(pb.is_aktif)

    def test_tanggal_selesai_sebelum_mulai_ditolak(self):
        p = PeriodeRekrutmen(
            sekolah=self.sekolah, nama="X", tgl_mulai=datetime.date(2027, 5, 1), tgl_selesai=datetime.date(2027, 1, 1)
        )
        with self.assertRaises(ValidationError):
            p.full_clean()

    def test_kuota_dan_gelombang_mewarisi_sekolah_dari_periode(self):
        p = buat_periode(self.sekolah)
        j = buat_jurusan(self.sekolah)
        k = KuotaJurusan.objects.create(periode=p, jurusan=j, kuota=34)
        g = Gelombang.objects.create(
            periode=p, nama="Gelombang 1", tgl_buka=datetime.date(2027, 1, 1), tgl_tutup=datetime.date(2027, 3, 31)
        )
        self.assertEqual(k.sekolah, self.sekolah)
        self.assertEqual(g.sekolah, self.sekolah)
        self.assertEqual(p.total_kuota, 34)

    def test_kuota_lintas_sekolah_ditolak(self):
        lain = buat_sekolah("sekolah-b")
        p = buat_periode(self.sekolah)
        j_lain = buat_jurusan(lain)
        with self.assertRaises(ValidationError):
            KuotaJurusan.objects.create(periode=p, jurusan=j_lain, kuota=10)

    def test_for_sekolah(self):
        lain = buat_sekolah("sekolah-b")
        ja = buat_jurusan(self.sekolah)
        buat_jurusan(lain)
        self.assertQuerySetEqual(Jurusan.objects.for_sekolah(self.sekolah), [ja])
        self.assertEqual(Jurusan.objects.for_sekolah(None).count(), 0)


class IsolasiTenantTest(TestCase):
    """Staf sekolah A tidak boleh melihat / mengubah data sekolah B."""

    def setUp(self):
        self.a = buat_sekolah("sekolah-a", nama="SMK Alfa")
        self.b = buat_sekolah("sekolah-b", nama="SMK Beta")
        self.humas_a = buat_user("humas_a", Peran.ADMIN_SEKOLAH, self.a)
        self.periode_a = buat_periode(self.a, nama="Periode Alfa")
        self.periode_b = buat_periode(self.b, nama="Periode Beta")
        self.jurusan_a = buat_jurusan(self.a, kode="RPL", nama="Jurusan Alfa")
        self.jurusan_b = buat_jurusan(self.b, kode="TKJ", nama="Jurusan Beta")
        self.gel_b = Gelombang.objects.create(
            periode=self.periode_b, nama="Gel Beta", tgl_buka=datetime.date(2027, 1, 1),
            tgl_tutup=datetime.date(2027, 2, 1),
        )
        self.client.login(username="humas_a", password=PASSWORD)

    def test_daftar_jurusan_hanya_milik_sendiri(self):
        r = self.client.get(reverse("sekolah:jurusan_list"))
        self.assertContains(r, "Jurusan Alfa")
        self.assertNotContains(r, "Jurusan Beta")

    def test_daftar_periode_hanya_milik_sendiri(self):
        r = self.client.get(reverse("sekolah:periode_list"))
        self.assertContains(r, "Periode Alfa")
        self.assertNotContains(r, "Periode Beta")

    def test_akses_objek_sekolah_lain_404(self):
        urls = [
            reverse("sekolah:jurusan_ubah", args=[self.jurusan_b.pk]),
            reverse("sekolah:jurusan_hapus", args=[self.jurusan_b.pk]),
            reverse("sekolah:periode_detail", args=[self.periode_b.pk]),
            reverse("sekolah:periode_ubah", args=[self.periode_b.pk]),
            reverse("sekolah:periode_hapus", args=[self.periode_b.pk]),
            reverse("sekolah:kuota_ubah", args=[self.periode_b.pk]),
            reverse("sekolah:gelombang_tambah", args=[self.periode_b.pk]),
            reverse("sekolah:gelombang_ubah", args=[self.gel_b.pk]),
            reverse("sekolah:gelombang_hapus", args=[self.gel_b.pk]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_tidak_bisa_hapus_atau_ubah_sekolah_lain_lewat_post(self):
        self.client.post(reverse("sekolah:jurusan_hapus", args=[self.jurusan_b.pk]))
        self.assertTrue(Jurusan.objects.filter(pk=self.jurusan_b.pk).exists())
        self.client.post(reverse("sekolah:periode_aktifkan", args=[self.periode_b.pk]))
        self.client.post(reverse("sekolah:jurusan_ubah", args=[self.jurusan_b.pk]), {"kode": "X", "nama": "Diretas"})
        self.jurusan_b.refresh_from_db()
        self.assertEqual(self.jurusan_b.nama, "Jurusan Beta")

    def test_data_baru_otomatis_milik_sekolah_user(self):
        r = self.client.post(
            reverse("sekolah:jurusan_tambah"), {"kode": "dkv", "nama": "Desain Komunikasi Visual", "urutan": 2, "is_aktif": "on"}
        )
        self.assertEqual(r.status_code, 302)
        j = Jurusan.objects.get(kode="DKV")
        self.assertEqual(j.sekolah, self.a)

    def test_kode_jurusan_boleh_sama_di_sekolah_berbeda(self):
        r = self.client.post(reverse("sekolah:jurusan_tambah"), {"kode": "TKJ", "nama": "TKJ Alfa", "urutan": 0})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Jurusan.objects.filter(kode="TKJ").count(), 2)

    def test_kode_jurusan_ganda_di_sekolah_sama_ditolak(self):
        r = self.client.post(reverse("sekolah:jurusan_tambah"), {"kode": "rpl", "nama": "Dobel", "urutan": 0})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "sudah dipakai")

    def test_halaman_kelola_sekolah_ditolak_untuk_staf(self):
        self.assertEqual(self.client.get(reverse("sekolah:sekolah_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("sekolah:sekolah_ubah", args=[self.b.pk])).status_code, 403)

    def test_staf_tidak_bisa_ganti_sekolah_lewat_session(self):
        r = self.client.post(reverse("sekolah:sekolah_pilih"), {"sekolah_id": self.b.pk})
        self.assertEqual(r.status_code, 403)
        s = self.client.session
        s["sekolah_aktif_id"] = self.b.pk
        s.save()
        r = self.client.get(reverse("sekolah:jurusan_list"))
        self.assertContains(r, "Jurusan Alfa")
        self.assertNotContains(r, "Jurusan Beta")


class AlurUtamaTest(TestCase):
    """Alur Ketua Humas: buat periode → jurusan → kuota → gelombang."""

    def setUp(self):
        self.sekolah = buat_sekolah()
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.sekolah)
        self.client.login(username="humas", password=PASSWORD)

    def test_alur_lengkap(self):
        r = self.client.post(
            reverse("sekolah:periode_tambah"),
            {
                "nama": "SPMB 2027/2028", "tgl_mulai": "2026-12-01", "tgl_selesai": "2027-07-31",
                "target_total": 200, "rasio_daftar": "0.35", "rasio_daftar_ulang": "0.85", "is_aktif": "on",
            },
        )
        periode = PeriodeRekrutmen.objects.get()
        self.assertRedirects(r, reverse("sekolah:periode_detail", args=[periode.pk]))
        self.assertEqual(periode.sekolah, self.sekolah)
        self.assertEqual(periode.rasio_daftar, Decimal("0.350"))

        for kode, nama in [("RPL", "Rekayasa Perangkat Lunak"), ("TKJ", "Teknik Komputer dan Jaringan")]:
            self.client.post(reverse("sekolah:jurusan_tambah"), {"kode": kode, "nama": nama, "urutan": 0, "is_aktif": "on"})
        rpl, tkj = Jurusan.objects.order_by("kode")

        r = self.client.post(
            reverse("sekolah:kuota_ubah", args=[periode.pk]), {f"jurusan_{rpl.pk}": 100, f"jurusan_{tkj.pk}": 100}
        )
        self.assertEqual(r.status_code, 302)
        self.assertEqual(periode.total_kuota, 200)
        # simpan ulang = update, bukan duplikat
        self.client.post(reverse("sekolah:kuota_ubah", args=[periode.pk]), {f"jurusan_{rpl.pk}": 110, f"jurusan_{tkj.pk}": 90})
        self.assertEqual(KuotaJurusan.objects.count(), 2)
        self.assertEqual(KuotaJurusan.objects.get(jurusan=rpl).kuota, 110)

        r = self.client.post(
            reverse("sekolah:gelombang_tambah", args=[periode.pk]),
            {"nama": "Gelombang 1", "tgl_buka": "2027-01-02", "tgl_tutup": "2027-03-31", "biaya_pendaftaran": 150000},
        )
        self.assertEqual(r.status_code, 302)
        g = Gelombang.objects.get()
        self.assertEqual((g.periode, g.sekolah), (periode, self.sekolah))

        r = self.client.get(reverse("sekolah:periode_detail", args=[periode.pk]))
        self.assertContains(r, "Gelombang 1")
        self.assertContains(r, "Rp150.000")
        self.assertContains(r, "673")

        r = self.client.get(reverse("core:beranda"))
        self.assertContains(r, "SPMB 2027/2028")

    def test_gelombang_tanggal_tutup_sebelum_buka_ditolak(self):
        periode = buat_periode(self.sekolah)
        r = self.client.post(
            reverse("sekolah:gelombang_tambah", args=[periode.pk]),
            {"nama": "G", "tgl_buka": "2027-03-01", "tgl_tutup": "2027-01-01", "biaya_pendaftaran": 0},
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Gelombang.objects.exists())

    def test_aktifkan_periode(self):
        p1 = buat_periode(self.sekolah, nama="P1", aktif=True)
        p2 = buat_periode(self.sekolah, nama="P2", aktif=False)
        self.client.post(reverse("sekolah:periode_aktifkan", args=[p2.pk]))
        p1.refresh_from_db()
        p2.refresh_from_db()
        self.assertTrue(p2.is_aktif)
        self.assertFalse(p1.is_aktif)


class HakAksesPeranTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah()
        self.periode = buat_periode(self.sekolah)
        self.jurusan = buat_jurusan(self.sekolah)

    def test_kepala_sekolah_read_only(self):
        buat_user("kepsek", Peran.KEPALA_SEKOLAH, self.sekolah)
        self.client.login(username="kepsek", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("sekolah:jurusan_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("sekolah:periode_detail", args=[self.periode.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("sekolah:jurusan_tambah")).status_code, 403)
        self.assertEqual(self.client.get(reverse("sekolah:periode_ubah", args=[self.periode.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("sekolah:jurusan_hapus", args=[self.jurusan.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("sekolah:kuota_ubah", args=[self.periode.pk])).status_code, 403)
        self.assertTrue(Jurusan.objects.filter(pk=self.jurusan.pk).exists())

    def test_anggota_tidak_bisa_mengubah_pengaturan(self):
        buat_user("panitia", Peran.ANGGOTA, self.sekolah)
        self.client.login(username="panitia", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("sekolah:periode_tambah")).status_code, 403)
        self.assertEqual(self.client.get(reverse("sekolah:jurusan_list")).status_code, 200)

    def test_tamu_diarahkan_ke_login(self):
        r = self.client.get(reverse("sekolah:jurusan_list"))
        self.assertRedirects(r, f"{reverse('akun:masuk')}?next={reverse('sekolah:jurusan_list')}")


class SuperAdminTest(TestCase):
    def setUp(self):
        self.a = buat_sekolah("sekolah-a", nama="SMK Alfa")
        self.b = buat_sekolah("sekolah-b", nama="SMK Beta")
        buat_jurusan(self.a, nama="Jurusan Alfa")
        buat_jurusan(self.b, kode="TKJ", nama="Jurusan Beta")
        buat_user("cv", Peran.SUPER_ADMIN)
        self.client.login(username="cv", password=PASSWORD)

    def test_crud_sekolah(self):
        r = self.client.post(
            reverse("sekolah:sekolah_tambah"),
            {"nama": "SMA Gamma", "slug": "Gamma", "jenjang": "SMA", "warna_utama": "#123456",
             "status_langganan": "trial", "wa_mode": "link", "wa_token": "rahasia-123"},
        )
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["form"].errors)
        s = Sekolah.objects.get(slug="gamma")
        self.assertEqual(s.wa_token, "rahasia-123")

        # token tidak pernah tampil di form ubah, dan tetap tersimpan bila dikosongkan
        r = self.client.get(reverse("sekolah:sekolah_ubah", args=[s.pk]))
        self.assertNotContains(r, "rahasia-123")
        self.client.post(
            reverse("sekolah:sekolah_ubah", args=[s.pk]),
            {"nama": "SMA Gamma Baru", "slug": "gamma", "jenjang": "SMA", "warna_utama": "#123456",
             "status_langganan": "aktif", "wa_mode": "link", "wa_token": ""},
        )
        s.refresh_from_db()
        self.assertEqual((s.nama, s.wa_token), ("SMA Gamma Baru", "rahasia-123"))

        # hapus wajib konfirmasi slug
        self.client.post(reverse("sekolah:sekolah_hapus", args=[s.pk]), {"konfirmasi": "salah"})
        self.assertTrue(Sekolah.objects.filter(pk=s.pk).exists())
        self.client.post(reverse("sekolah:sekolah_hapus", args=[s.pk]), {"konfirmasi": "gamma"})
        self.assertFalse(Sekolah.objects.filter(pk=s.pk).exists())

    def test_tanpa_sekolah_dipilih_diarahkan_ke_daftar_sekolah(self):
        r = self.client.get(reverse("sekolah:jurusan_list"))
        self.assertRedirects(r, reverse("sekolah:sekolah_list"))

    def test_pilih_sekolah_lalu_data_terfilter(self):
        self.client.post(reverse("sekolah:sekolah_pilih"), {"sekolah_id": self.b.pk})
        r = self.client.get(reverse("sekolah:jurusan_list"))
        self.assertContains(r, "Jurusan Beta")
        self.assertNotContains(r, "Jurusan Alfa")
        self.client.post(reverse("sekolah:sekolah_pilih"), {"sekolah_id": self.a.pk})
        r = self.client.get(reverse("sekolah:jurusan_list"))
        self.assertContains(r, "Jurusan Alfa")
        self.assertNotContains(r, "Jurusan Beta")


class HalamanPublikTest(TestCase):
    def test_halaman_publik_per_slug(self):
        a = buat_sekolah("alfa", nama="SMK Alfa Publik", no_wa_humas="0812-3456-789")
        buat_sekolah("beta", nama="SMK Beta Publik")
        buat_jurusan(a, nama="Multimedia Alfa")
        r = self.client.get("/s/alfa/")
        self.assertContains(r, "SMK Alfa Publik")
        self.assertContains(r, "Multimedia Alfa")
        self.assertContains(r, "https://wa.me/628123456789")
        self.assertNotContains(r, "SMK Beta Publik")

    def test_slug_tidak_dikenal_404(self):
        self.assertEqual(self.client.get("/s/tidak-ada/").status_code, 404)


class SmokeHalamanTest(TestCase):
    """Semua halaman panel dapat dirender tanpa error."""

    def test_semua_halaman_get(self):
        s = buat_sekolah()
        p = buat_periode(s)
        j = buat_jurusan(s)
        g = Gelombang.objects.create(
            periode=p, nama="Gelombang 1", tgl_buka=datetime.date(2027, 1, 1), tgl_tutup=datetime.date(2027, 2, 1)
        )
        buat_user("cv", Peran.SUPER_ADMIN)
        self.client.login(username="cv", password=PASSWORD)
        self.client.post(reverse("sekolah:sekolah_pilih"), {"sekolah_id": s.pk})
        urls = [
            reverse("core:beranda"),
            reverse("sekolah:sekolah_list"),
            reverse("sekolah:sekolah_tambah"),
            reverse("sekolah:sekolah_ubah", args=[s.pk]),
            reverse("sekolah:sekolah_hapus", args=[s.pk]),
            reverse("sekolah:periode_list"),
            reverse("sekolah:periode_tambah"),
            reverse("sekolah:periode_detail", args=[p.pk]),
            reverse("sekolah:periode_ubah", args=[p.pk]),
            reverse("sekolah:periode_hapus", args=[p.pk]),
            reverse("sekolah:kuota_ubah", args=[p.pk]),
            reverse("sekolah:gelombang_tambah", args=[p.pk]),
            reverse("sekolah:gelombang_ubah", args=[g.pk]),
            reverse("sekolah:gelombang_hapus", args=[g.pk]),
            reverse("sekolah:jurusan_list"),
            reverse("sekolah:jurusan_tambah"),
            reverse("sekolah:jurusan_ubah", args=[j.pk]),
            reverse("sekolah:jurusan_hapus", args=[j.pk]),
            reverse("admin:index"),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class HapusDataSendiriTest(TestCase):
    """Regresi: konfirmasi hapus (form tanpa instance) harus berhasil untuk data sendiri."""

    def test_hapus_jurusan_gelombang_periode(self):
        s = buat_sekolah()
        p = buat_periode(s)
        j = buat_jurusan(s)
        g = Gelombang.objects.create(
            periode=p, nama="G1", tgl_buka=datetime.date(2027, 1, 1), tgl_tutup=datetime.date(2027, 2, 1)
        )
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        self.assertRedirects(self.client.post(reverse("sekolah:jurusan_hapus", args=[j.pk])), reverse("sekolah:jurusan_list"))
        self.assertRedirects(
            self.client.post(reverse("sekolah:gelombang_hapus", args=[g.pk])), reverse("sekolah:periode_detail", args=[p.pk])
        )
        self.assertRedirects(self.client.post(reverse("sekolah:periode_hapus", args=[p.pk])), reverse("sekolah:periode_list"))
        self.assertFalse(Jurusan.objects.exists() or Gelombang.objects.exists() or PeriodeRekrutmen.objects.exists())
