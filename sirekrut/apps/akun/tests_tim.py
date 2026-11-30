from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.core.testing import PASSWORD, buat_sekolah, buat_user

from .models import Peran

User = get_user_model()
SANDI = "Sandi-Kuat-2027!"


class KelolaTimTest(TestCase):
    def setUp(self):
        self.s = buat_sekolah()
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)

    def data(self, **kw):
        d = {"nama": "Budi Santoso", "username": "budi_humas", "email": "budi@contoh.test", "no_wa": "0813 1111 2222",
             "peran": Peran.ANGGOTA, "password": SANDI}
        d.update(kw)
        return d

    def test_tambah_anggota_lalu_login(self):
        self.assertRedirects(self.client.post(reverse("tim:tambah"), self.data()), reverse("tim:list"))
        u = User.objects.get(username="budi_humas")
        self.assertEqual((u.first_name, u.last_name, u.profil.sekolah, u.profil.peran, u.profil.no_wa),
                         ("Budi", "Santoso", self.s, "anggota", "6281311112222"))
        self.assertContains(self.client.get(reverse("tim:list")), "Budi Santoso")
        self.client.logout()
        self.assertTrue(self.client.login(username="budi_humas", password=SANDI))

    def test_validasi(self):
        r = self.client.post(reverse("tim:tambah"), self.data(peran=Peran.SUPER_ADMIN))
        self.assertIn("peran", r.context["form"].errors)  # tidak bisa membuat super admin
        self.assertFalse(User.objects.filter(username="budi_humas").exists())
        r = self.client.post(reverse("tim:tambah"), self.data(username="humas"))
        self.assertContains(r, "Username sudah dipakai")
        r = self.client.post(reverse("tim:tambah"), self.data(password="123"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="budi_humas").exists())

    def test_ubah_dan_atur_sandi(self):
        u = buat_user("x", Peran.ANGGOTA, self.s)
        r = self.client.post(reverse("tim:ubah", args=[u.pk]), {"nama": "X Baru", "email": "", "no_wa": "",
                                                                "peran": Peran.KEPALA_SEKOLAH, "is_active": ""})
        self.assertRedirects(r, reverse("tim:list"))
        u.refresh_from_db()
        self.assertEqual((u.first_name, u.profil.peran, u.is_active), ("X", "kepala_sekolah", False))
        self.assertTrue(u.groups.filter(name="Kepala Sekolah").exists())
        self.client.post(reverse("tim:sandi", args=[u.pk]), {"password": SANDI})
        u.refresh_from_db()
        self.assertTrue(u.check_password(SANDI))

    def test_tidak_bisa_turunkan_diri_sendiri(self):
        r = self.client.post(reverse("tim:ubah", args=[self.humas.pk]), {"nama": "Humas", "peran": Peran.ANGGOTA,
                                                                          "is_active": "on"})
        self.assertContains(r, "tidak bisa mengubah peran")
        self.humas.refresh_from_db()
        self.assertEqual(self.humas.profil.peran, "admin_sekolah")

    def test_isolasi_dan_izin(self):
        luar = buat_user("staf_sekolah_beta", Peran.ANGGOTA, buat_sekolah("b"))
        self.assertNotContains(self.client.get(reverse("tim:list")), "staf_sekolah_beta")
        self.assertEqual(self.client.get(reverse("tim:ubah", args=[luar.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("tim:sandi", args=[luar.pk]), {"password": SANDI}).status_code, 404)
        self.client.logout()
        for peran in (Peran.ANGGOTA, Peran.KEPALA_SEKOLAH):
            buat_user(f"u_{peran}", peran, self.s)
            self.client.login(username=f"u_{peran}", password=PASSWORD)
            self.assertEqual(self.client.get(reverse("tim:list")).status_code, 403)
            self.assertEqual(self.client.get(reverse("tim:tambah")).status_code, 403)
            self.client.logout()
