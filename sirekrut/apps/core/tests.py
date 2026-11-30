from django.template import Context, Template
from django.test import SimpleTestCase, TestCase

from apps.akun.models import Peran

from .context_processors import hex_ke_rgb
from .testing import PASSWORD, buat_sekolah, buat_user
from .utils import normalisasi_wa


class UtilTest(SimpleTestCase):
    def test_hex_ke_rgb(self):
        self.assertEqual(hex_ke_rgb("#059669"), "5 150 105")
        self.assertEqual(hex_ke_rgb("salah"), "5 150 105")

    def test_normalisasi_wa(self):
        self.assertEqual(normalisasi_wa("0812-3456 789"), "628123456789")
        self.assertEqual(normalisasi_wa("+62 812 345"), "62812345")
        self.assertEqual(normalisasi_wa("812345"), "62812345")

    def test_filter_rupiah_dan_persen(self):
        t = Template("{% load sirekrut %}{{ a|rupiah }} {{ b|persen }}")
        self.assertEqual(t.render(Context({"a": 1500000, "b": 0.35})), "Rp1.500.000 35%")

    def test_format_tanggal_indonesia(self):
        import datetime

        t = Template("{{ d }}")
        self.assertEqual(t.render(Context({"d": datetime.date(2026, 11, 30)})), "30 November 2026")


class WarnaTemaTest(TestCase):
    def test_warna_sekolah_dipakai_di_panel(self):
        s = buat_sekolah(warna_utama="#1d4ed8")
        buat_user("u", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="u", password=PASSWORD)
        r = self.client.get("/panel/")
        self.assertContains(r, "--warna-utama-rgb: 29 78 216")
