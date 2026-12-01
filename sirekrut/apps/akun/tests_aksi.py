"""Aksi massal Tim: kirim akun via WA (sandi baru), nonaktifkan/aktifkan, hapus; ganti sandi sendiri."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.core.testing import PASSWORD, buat_sekolah, buat_user

from .models import Peran

User = get_user_model()


class AksiTimTest(TestCase):
    def setUp(self):
        self.s = buat_sekolah("alfa")
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.g1 = buat_user("guru1", Peran.ANGGOTA, self.s, first_name="Guru Satu")
        self.g1.profil.no_wa = "6281211110001"
        self.g1.profil.save()
        self.g2 = buat_user("guru2", Peran.ANGGOTA, self.s)
        self.lain = buat_user("orang_lain", Peran.ANGGOTA, buat_sekolah("beta"))
        self.client.login(username="humas", password=PASSWORD)
        self.url = reverse("tim:aksi")

    def test_kirim_akun_via_wa_membuat_sandi_baru(self):
        self.assertContains(self.client.get(reverse("tim:list")), "Kirim akun via WA")
        r = self.client.post(self.url, {"aksi": "wa", "pilih": [self.g1.pk, self.g2.pk, self.lain.pk, self.humas.pk]})
        baris = r.context["baris"]
        self.assertEqual({b["user"].username for b in baris}, {"guru1", "guru2"})  # sekolah lain & diri sendiri tidak
        b1 = next(b for b in baris if b["user"].username == "guru1")
        self.assertTrue(User.objects.get(pk=self.g1.pk).check_password(b1["sandi"]))
        self.assertFalse(User.objects.get(pk=self.g1.pk).check_password(PASSWORD))
        self.assertIn("https://wa.me/6281211110001", b1["wa"])
        self.assertIn(b1["sandi"], b1["isi"])
        self.assertIn(reverse("akun:masuk"), b1["isi"])
        self.assertContains(r, "Salin pesan (no. WA kosong)")  # guru2 tanpa no. WA

    def test_nonaktifkan_aktifkan(self):
        self.client.post(self.url, {"aksi": "nonaktifkan", "pilih": [self.g1.pk, self.humas.pk]})
        self.assertFalse(User.objects.get(pk=self.g1.pk).is_active)
        self.assertTrue(User.objects.get(pk=self.humas.pk).is_active)  # tidak bisa menonaktifkan diri sendiri
        self.client.post(self.url, {"aksi": "aktifkan", "pilih": [self.g1.pk]})
        self.assertTrue(User.objects.get(pk=self.g1.pk).is_active)

    def test_hapus_dengan_konfirmasi(self):
        r = self.client.post(self.url, {"aksi": "hapus", "pilih": [self.g1.pk, self.g2.pk]})
        self.assertContains(r, "akan dihapus permanen")
        self.assertTrue(User.objects.filter(pk=self.g1.pk).exists())
        self.client.post(self.url, {"aksi": "hapus_konfirmasi", "pilih": [self.g1.pk, self.g2.pk, self.lain.pk]})
        self.assertFalse(User.objects.filter(pk__in=[self.g1.pk, self.g2.pk]).exists())
        self.assertTrue(User.objects.filter(pk=self.lain.pk).exists())  # sekolah lain aman

    def test_anggota_tidak_bisa(self):
        self.client.login(username="guru1", password=PASSWORD)
        self.assertEqual(self.client.post(self.url, {"aksi": "wa", "pilih": [self.g2.pk]}).status_code, 403)

    def test_ganti_sandi_sendiri(self):
        self.client.login(username="guru1", password=PASSWORD)
        r = self.client.post(reverse("akun:ganti_sandi"), {"old_password": PASSWORD, "new_password1": "SandiBaru-2027!",
                                                          "new_password2": "SandiBaru-2027!"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.get(pk=self.g1.pk).check_password("SandiBaru-2027!"))
        self.assertContains(self.client.get(reverse("akun:ganti_sandi")), "Ganti Sandi")
