"""Tahap 9: seed_demo, pengujian menyeluruh per peran, & hardening keamanan."""
import io
import os
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.calon.models import Calon
from apps.pendaftaran.models import Pendaftaran
from apps.sekolah.models import Sekolah

from .checks import cek_berkas_privat, cek_produksi

User = get_user_model()
SANDI = "Demo-Sandi-2027!"


def jalankan_seed(*args):
    out = io.StringIO()
    with mock.patch.dict(os.environ, {"DEMO_PASSWORD": SANDI}):
        call_command("seed_demo", *args, stdout=out)
    return out.getvalue()


class SeedDemoTest(TestCase):
    def test_isi_sesuai_spec(self):
        keluaran = jalankan_seed()
        s = Sekolah.objects.get()
        p = s.periode_aktif
        self.assertEqual((s.slug, s.is_pesantren, s.warna_utama, p.nama, p.target_total, p.kebutuhan_calon),
                         ("smknj", True, "#059669", "SPMB 2027/2028", 200, 673))
        self.assertEqual(s.jurusan_set.count(), 6)
        self.assertEqual(p.total_kuota, 200)
        self.assertEqual(p.gelombang_set.count(), 3)
        self.assertEqual(Calon.objects.filter(sekolah=s).count(), 60)
        self.assertEqual(s.sekolahasal_set.count(), 15)
        self.assertEqual(p.perekrut_set.count(), 6)  # 5 perekrut + 1 guru wajib rekrut
        self.assertEqual(p.acara_set.count(), 2)
        self.assertEqual(p.target_bulanan.count(), 8)
        self.assertEqual(p.target_bulanan.last().target_calon_kumulatif, 700)
        self.assertEqual(p.tugas.count(), 22)
        self.assertEqual(Pendaftaran.objects.filter(sekolah=s).count(), 11)  # 8 mendaftar + 3 daftar ulang
        for u in ("superadmin", "kepsek_demo", "humas_demo", "panitia_demo"):
            self.assertTrue(User.objects.get(username=u).check_password(SANDI), u)
        self.assertIn("FIKTIF", keluaran)
        self.assertIsNotNone(layanan_gelombang(p))  # pendaftaran online bisa langsung dicoba

    def test_tidak_menimpa_tanpa_reset_dan_superadmin_lama_aman(self):
        User.objects.create_superuser("superadmin", "", "sandi-milik-pengguna-123")
        jalankan_seed()
        with self.assertRaisesMessage(CommandError, "--reset"):
            jalankan_seed()
        keluaran = jalankan_seed("--reset")
        self.assertEqual(Sekolah.objects.count(), 1)
        self.assertEqual(Calon.objects.count(), 60)
        self.assertTrue(User.objects.get(username="superadmin").check_password("sandi-milik-pengguna-123"))
        self.assertIn("TIDAK diubah", keluaran)


def layanan_gelombang(p):
    from apps.pendaftaran.layanan import gelombang_dibuka

    return gelombang_dibuka(p)


class AlurMenyeluruhTest(TestCase):
    """Semua halaman utama terbuka untuk tiap peran dengan data demo yang lengkap."""

    @classmethod
    def setUpTestData(cls):
        jalankan_seed()

    def setUp(self):
        cache.clear()

    def masuk(self, username):
        self.assertTrue(self.client.login(username=username, password=SANDI))

    def test_halaman_per_peran(self):
        s = Sekolah.objects.get()
        calon = Calon.objects.filter(sekolah=s).first()
        daftar = Pendaftaran.objects.filter(sekolah=s).first()
        semua = ["core:beranda", "rencana:papan", "rencana:target", "calon:list", "calon:pipeline",
                 "promosi:sumber_list", "promosi:sekolahasal_list", "referensi:list", "acara:list",
                 "pendaftaran:list", "sekolah:periode_list", "sekolah:jurusan_list"]
        khusus_admin = ["dashboard:laporan", "dashboard:cetak", "notifikasi:pengaturan", "notifikasi:template_list",
                        "tim:list", "promosi:konten_utama", "rencana:wizard", "calon:import"]
        for username, boleh_admin in (("humas_demo", True), ("kepsek_demo", False), ("panitia_demo", False)):
            self.client.logout()
            self.masuk(username)
            with self.subTest(user=username):
                for nama in semua:
                    self.assertEqual(self.client.get(reverse(nama)).status_code, 200, nama)
                self.assertEqual(self.client.get(reverse("calon:detail", args=[calon.pk])).status_code, 200)
                self.assertEqual(self.client.get(reverse("pendaftaran:detail", args=[daftar.pk])).status_code, 200)
                for nama in khusus_admin:
                    kode = self.client.get(reverse(nama)).status_code
                    if boleh_admin:
                        self.assertEqual(kode, 200, nama)
                    elif not (username == "kepsek_demo" and nama.startswith("dashboard:")):
                        self.assertEqual(kode, 403, f"{username} {nama}")
        # super admin: langganan & semua sekolah
        self.client.logout()
        self.masuk("superadmin")
        self.client.post(reverse("sekolah:sekolah_pilih"), {"sekolah_id": s.pk})
        for nama in ("langganan:daftar", "sekolah:sekolah_list", "core:beranda", "dashboard:laporan"):
            self.assertEqual(self.client.get(reverse(nama)).status_code, 200, nama)

    def test_halaman_publik(self):
        s = Sekolah.objects.get()
        acara = s.acara_set.order_by("-tanggal").first()
        perekrut = s.periode_aktif.perekrut_set.first()
        for url in [f"/s/{s.slug}/", reverse("publik:minat", args=[s.slug]), reverse("publik:daftar", args=[s.slug]),
                    reverse("publik:daftar_langkah", args=[s.slug, 1]), reverse("publik:cek_status", args=[s.slug]),
                    reverse("publik:acara_list", args=[s.slug]), reverse("publik:acara_daftar", args=[s.slug, acara.pk]),
                    perekrut.path_dashboard]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        r = self.client.get(f"/s/{s.slug}/")
        self.assertContains(r, "Daftar Online Sekarang")
        self.assertContains(r, "Kehidupan asrama")

    def test_insentif_dan_pusat_impor_dengan_data_demo(self):
        from apps.insentif.models import KlaimInsentif

        self.masuk("humas_demo")
        for nama in ("insentif:daftar", "insentif:rekap", "insentif:pengaturan", "impor:pusat"):
            self.assertEqual(self.client.get(reverse(nama)).status_code, 200, nama)
        klaim = KlaimInsentif.objects.all()
        self.assertTrue(klaim.exists())
        for k in klaim[:5]:
            self.assertEqual(self.client.get(reverse("insentif:detail", args=[k.pk])).status_code, 200)
        guru = klaim.filter(perekrut__kategori="guru").first()
        if guru:
            self.assertEqual(guru.nominal, 0)
        self.client.logout()
        self.masuk("panitia_demo")
        self.assertEqual(self.client.get(reverse("insentif:daftar")).status_code, 403)

    def test_dashboard_berisi_angka_demo(self):
        self.masuk("humas_demo")
        st = self.client.get(reverse("core:beranda")).context["st"]
        self.assertEqual((st.kartu["calon"], st.kartu["pendaftar"], st.kartu["daftar_ulang"]), (60, 11, 3))
        self.assertTrue(st.per_jenis_sumber)


class KeamananTest(TestCase):
    def setUp(self):
        cache.clear()

    def test_kunci_login_setelah_5_gagal(self):
        User.objects.create_user("korban", password=SANDI)
        url = reverse("akun:masuk")
        for _ in range(5):
            self.assertContains(self.client.post(url, {"username": "korban", "password": "salah"}), "salah")
        r = self.client.post(url, {"username": "korban", "password": SANDI})  # sandi benar pun ditolak sementara
        self.assertEqual(r.status_code, 429)
        self.assertContains(r, "Terlalu banyak percobaan", status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)
        cache.clear()
        self.assertEqual(self.client.post(url, {"username": "korban", "password": SANDI}).status_code, 302)

    def test_honeypot_wizard_pendaftaran(self):
        from apps.pendaftaran.tests import DATA_SISWA, siapkan_sekolah

        siapkan_sekolah("alfa")
        r = self.client.post(reverse("publik:daftar_langkah", args=["alfa", 1]), {**DATA_SISWA, "website": "spam"})
        self.assertRedirects(r, reverse("publik:daftar", args=["alfa"]))
        self.assertFalse(Pendaftaran.objects.exists())

    @override_settings(DEBUG=False)
    def test_halaman_404_bahasa_indonesia(self):
        r = self.client.get("/tidak-ada-halaman-ini/")
        self.assertContains(r, "Halaman tidak ditemukan", status_code=404)

    def test_csrf_ditegakkan_di_form_publik(self):
        from django.test import Client

        siapkan = Sekolah.objects.create(nama="SMK Uji", slug="uji")
        c = Client(enforce_csrf_checks=True)
        r = c.post(reverse("publik:minat", args=[siapkan.slug]), {"nama": "x"})
        self.assertEqual(r.status_code, 403)
        self.assertContains(r, "Sesi kedaluwarsa", status_code=403)

    def test_admin_url_bisa_diganti(self):
        from django.conf import settings

        self.assertEqual(reverse("admin:index"), "/" + settings.ADMIN_URL)


class SystemCheckTest(TestCase):
    def test_berkas_privat_di_folder_publik_adalah_error(self, *a):
        with override_settings(MEDIA_ROOT="/srv/publik/media", PRIVATE_MEDIA_ROOT="/srv/publik/media/privat"):
            self.assertEqual([e.id for e in cek_berkas_privat(None)], ["sirekrut.E001"])
        with override_settings(MEDIA_ROOT="/srv/publik/media", PRIVATE_MEDIA_ROOT="/srv/rahasia"):
            self.assertEqual(cek_berkas_privat(None), [])

    def test_peringatan_deploy(self):
        with override_settings(SITE_URL="", ADMIN_URL="django-admin/", TAILWIND_MODE="cdn"):
            self.assertEqual(sorted(e.id for e in cek_produksi(None)),
                             ["sirekrut.W001", "sirekrut.W003", "sirekrut.W004"])
        with override_settings(SITE_URL="https://sirekrut.contoh.id", ADMIN_URL="kelola-xyz/", TAILWIND_MODE="build"):
            self.assertEqual(cek_produksi(None), [])

    def test_pengaturan_produksi_menolak_konfigurasi_kosong(self):
        import importlib
        import sys

        from django.core.exceptions import ImproperlyConfigured

        sys.modules.pop("config.settings.prod", None)
        with mock.patch.dict(os.environ, {"SECRET_KEY": "", "ALLOWED_HOSTS": ""}):
            with self.assertRaises(ImproperlyConfigured):
                importlib.import_module("config.settings.prod")
        sys.modules.pop("config.settings.prod", None)
        with mock.patch.dict(os.environ, {"SECRET_KEY": "k" * 50, "ALLOWED_HOSTS": ""}):
            with self.assertRaisesMessage(ImproperlyConfigured, "ALLOWED_HOSTS"):
                importlib.import_module("config.settings.prod")
        sys.modules.pop("config.settings.prod", None)
        with mock.patch.dict(os.environ, {"SECRET_KEY": "k" * 50, "ALLOWED_HOSTS": "sirekrut.contoh.id"}):
            prod = importlib.import_module("config.settings.prod")
        self.assertEqual((prod.DEBUG, prod.SESSION_COOKIE_SECURE, prod.CSRF_COOKIE_HTTPONLY), (False, True, True))
        self.assertIn("whitenoise", prod.STORAGES["staticfiles"]["BACKEND"])
        sys.modules.pop("config.settings.prod", None)


class HapusDataBerpendaftarTest(TestCase):
    """Regresi: sekolah/jurusan yang sudah punya pendaftar."""

    def test_hapus_sekolah_dan_jurusan(self):
        from apps.akun.models import Peran
        from apps.core.testing import PASSWORD, buat_user
        from apps.pendaftaran.tests import buat_pendaftaran, siapkan_sekolah

        s, p, rpl, _ = siapkan_sekolah("alfa")
        buat_pendaftaran(p)
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.post(reverse("sekolah:jurusan_hapus", args=[rpl.pk]), follow=True)
        self.assertContains(r, "sudah dipilih pendaftar")
        self.assertTrue(type(rpl).objects.filter(pk=rpl.pk).exists())
        self.client.logout()
        buat_user("cv", Peran.SUPER_ADMIN)
        self.client.login(username="cv", password=PASSWORD)
        self.client.post(reverse("sekolah:sekolah_hapus", args=[s.pk]), {"konfirmasi": "alfa"})
        self.assertFalse(Sekolah.objects.filter(pk=s.pk).exists())
        self.assertFalse(Pendaftaran.objects.exists())


class PaketDeployTest(TestCase):
    def test_pengaturan_mysql(self):
        import importlib
        import sys

        sys.modules.pop("config.settings.base", None)
        with mock.patch.dict(os.environ, {"DATABASE_URL": "mysql://u:s%40ndi@localhost:3306/db"}):
            base = importlib.import_module("config.settings.base")
        sys.modules.pop("config.settings.base", None)
        importlib.import_module("config.settings.base")
        db = base.DATABASES["default"]
        self.assertEqual((db["ENGINE"], db["PASSWORD"], db["OPTIONS"]["charset"]),
                         ("django.db.backends.mysql", "s@ndi", "utf8mb4"))

    def test_isi_paket_tanpa_rahasia(self):
        import importlib.util
        import tempfile
        import zipfile
        from pathlib import Path

        from django.conf import settings

        spec = importlib.util.spec_from_file_location("buat_paket", settings.BASE_DIR / "deploy" / "buat_paket.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as tmp:
            mod.DIST = Path(tmp)
            with contextlib_redirect():
                paket = mod.buat_paket()
            nama = zipfile.ZipFile(paket).namelist()
        for wajib in ("manage.py", "passenger_wsgi.py", "requirements-produksi.txt", "deploy/pasca_unggah.sh",
                      "apps/core/models.py", "templates/base_admin.html"):
            self.assertIn(wajib, nama)
        for terlarang in (".env", "db.sqlite3"):
            self.assertNotIn(terlarang, nama)
        self.assertFalse([n for n in nama if n.startswith(("venv/", "private_media/")) or "__pycache__" in n])


def contextlib_redirect():
    import contextlib

    return contextlib.redirect_stdout(io.StringIO())
