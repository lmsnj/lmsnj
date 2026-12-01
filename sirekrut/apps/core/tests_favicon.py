from django.test import TestCase
from django.urls import reverse

from apps.akun.models import Peran

from .favicon import inisial
from .testing import PASSWORD, buat_sekolah, buat_user


class FaviconTest(TestCase):
    def test_inisial(self):
        self.assertEqual(inisial("SMK Negeri 1 Harapan Bangsa"), "HB")
        self.assertEqual(inisial("SMAN Harapan"), "H")
        self.assertEqual(inisial("SMK"), "S")
        self.assertEqual(inisial(""), "S")

    def test_favicon_bawaan_dan_ico(self):
        r = self.client.get("/favicon.svg")
        self.assertEqual(r["Content-Type"], "image/svg+xml")
        self.assertContains(r, ">S</text>")
        self.assertRedirects(self.client.get("/favicon.ico"), "/favicon.svg", status_code=301)

    def test_favicon_sekolah_warna_dan_inisial(self):
        s = buat_sekolah("hb", nama="SMK Harapan Bangsa", warna_utama="#1d4ed8")
        r = self.client.get(reverse("favicon_sekolah", args=["hb"]))
        self.assertContains(r, 'fill="#1d4ed8"')
        self.assertContains(r, ">HB</text>")
        self.assertEqual(self.client.get(reverse("favicon_sekolah", args=["tidak-ada"])).status_code, 404)
        self.assertTrue(s.pk)

    def test_halaman_memakai_favicon_yang_tepat(self):
        self.assertContains(self.client.get(reverse("akun:masuk")), 'href="/favicon.svg"')
        s = buat_sekolah("hb", nama="SMK Harapan Bangsa")
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        self.assertContains(self.client.get(reverse("tim:list")), "/favicon/hb.svg")
