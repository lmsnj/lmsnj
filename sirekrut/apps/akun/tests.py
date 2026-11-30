from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.core.testing import PASSWORD, buat_sekolah, buat_user

from .models import NAMA_GRUP, Peran, Profil

User = get_user_model()


class ProfilTest(TestCase):
    def test_profil_otomatis_dibuat(self):
        u = User.objects.create_user("baru", password="x")
        self.assertEqual(u.profil.peran, Peran.ANGGOTA)

    def test_superuser_menjadi_super_admin(self):
        u = User.objects.create_superuser("root", "root@contoh.test", "x")
        self.assertTrue(u.profil.is_super_admin)

    def test_grup_mengikuti_peran(self):
        s = buat_sekolah()
        u = buat_user("x", Peran.KEPALA_SEKOLAH, s)
        self.assertEqual(list(u.groups.values_list("name", flat=True)), [NAMA_GRUP[Peran.KEPALA_SEKOLAH]])
        u.profil.peran = Peran.ADMIN_SEKOLAH
        u.profil.save()
        self.assertEqual(list(u.groups.values_list("name", flat=True)), [NAMA_GRUP[Peran.ADMIN_SEKOLAH]])

    def test_grup_peran_punya_izin(self):
        humas = Group.objects.get(name=NAMA_GRUP[Peran.ADMIN_SEKOLAH])
        kepsek = Group.objects.get(name=NAMA_GRUP[Peran.KEPALA_SEKOLAH])
        self.assertTrue(humas.permissions.filter(codename="add_jurusan").exists())
        self.assertFalse(kepsek.permissions.filter(codename="add_jurusan").exists())
        self.assertTrue(kepsek.permissions.filter(codename="view_jurusan").exists())

    def test_peran_selain_super_admin_wajib_sekolah(self):
        u = User.objects.create_user("y", password="x")
        p = u.profil
        p.peran = Peran.ADMIN_SEKOLAH
        with self.assertRaises(ValidationError):
            p.full_clean()

    def test_super_admin_tidak_terikat_sekolah(self):
        s = buat_sekolah()
        u = buat_user("cv", Peran.SUPER_ADMIN, s)
        self.assertIsNone(Profil.objects.get(user=u).sekolah)


class LoginTest(TestCase):
    def setUp(self):
        self.s = buat_sekolah()
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.s, email="humas@contoh.test")

    def test_halaman_login_netral(self):
        r = self.client.get(reverse("akun:masuk"))
        self.assertContains(r, "Masuk ke akun Anda")
        self.assertContains(r, "Hubungi admin sekolah")
        self.assertNotContains(r, "Super Admin")

    def test_login_dengan_username(self):
        r = self.client.post(reverse("akun:masuk"), {"username": "humas", "password": PASSWORD})
        self.assertRedirects(r, reverse("core:beranda"))

    def test_login_dengan_email(self):
        r = self.client.post(reverse("akun:masuk"), {"username": "HUMAS@contoh.test", "password": PASSWORD})
        self.assertRedirects(r, reverse("core:beranda"))

    def test_login_salah(self):
        r = self.client.post(reverse("akun:masuk"), {"username": "humas", "password": "salah"})
        self.assertContains(r, "kata sandi salah")

    def test_logout_post(self):
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.post(reverse("akun:keluar"))
        self.assertRedirects(r, reverse("akun:masuk"))
        self.assertRedirects(self.client.get(reverse("core:beranda")), f"{reverse('akun:masuk')}?next=/panel/")

    def test_root_mengarahkan(self):
        self.assertRedirects(self.client.get("/"), reverse("akun:masuk"))
        self.client.login(username="humas", password=PASSWORD)
        self.assertRedirects(self.client.get("/"), reverse("core:beranda"))

    def test_staf_tanpa_sekolah_ditolak(self):
        User.objects.create_user("yatim", password=PASSWORD)  # peran anggota, tanpa sekolah
        self.client.login(username="yatim", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("core:beranda")).status_code, 403)
