"""Pendaftaran relawan/perekrut mandiri + persetujuan Humas (satuan & sekaligus)."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.akun.models import Peran
from apps.core.testing import PASSWORD, buat_user
from apps.pendaftaran.tests import siapkan_sekolah
from apps.promosi.models import SekolahAsal

from .models import PendaftaranPerekrut, Perekrut

User = get_user_model()
SANDI = "Relawan-Kuat-2027"


def data(**kw):
    d = {"nama": "Ust. Hasan Basri", "no_wa": "081255551111", "kategori": "alumni", "keterangan": "Alumni RPL 2015",
         "username": "hasan_rpl", "password": SANDI, "setuju": "on"}
    d.update(kw)
    return d


class RelawanTest(TestCase):
    def setUp(self):
        cache.clear()
        self.s, self.p, *_ = siapkan_sekolah("alfa")
        self.mts = SekolahAsal.objects.create(sekolah=self.s, nama="MTs Mitra")
        self.url = reverse("publik:jadi_perekrut", args=["alfa"])
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)

    def test_daftar_publik_lalu_disetujui_bisa_login_dan_input(self):
        r = self.client.post(self.url, data(sekolah_asal=self.mts.pk))
        self.assertRedirects(r, reverse("publik:relawan_terima_kasih", args=["alfa"]))
        pj = PendaftaranPerekrut.objects.get()
        self.assertNotEqual(pj.password_hash, SANDI)  # tersimpan ter-hash
        self.assertFalse(User.objects.filter(username="hasan_rpl").exists())  # belum ada akun sebelum disetujui
        self.client.login(username="humas", password=PASSWORD)
        self.assertContains(self.client.get(reverse("referensi:list")), "1 pendaftar relawan menunggu")
        self.assertContains(self.client.get(reverse("referensi:pengajuan")), "Ust. Hasan Basri")
        r = self.client.post(reverse("referensi:pengajuan_aksi"), {
            "aksi": "setujui", "pilih": [pj.pk], f"kategori_{pj.pk}": "guru_bk_mitra", f"pj_{pj.pk}": ["0", "1"]},
            follow=True)
        self.assertContains(r, "1 pengajuan disetujui")
        self.assertContains(r, "Kirim info akun via WA")
        prk = Perekrut.objects.get(nama="Ust. Hasan Basri")
        self.assertEqual((prk.kategori, prk.sekolah_asal, prk.no_wa, prk.user.profil.peran),
                         ("guru_bk_mitra", self.mts, "6281255551111", Peran.PEREKRUT))
        self.client.logout()
        self.assertTrue(self.client.login(username="hasan_rpl", password=SANDI))
        self.assertContains(self.client.get(reverse("insentif:bawaan")), prk.kode_ref)

    def test_setujui_sekaligus_dan_tolak(self):
        for i in range(3):
            self.client.post(self.url, data(nama=f"Relawan {i}", no_wa=f"08125555000{i}", username=f"relawan_{i}"))
        ids = list(PendaftaranPerekrut.objects.values_list("pk", flat=True))
        self.client.login(username="humas", password=PASSWORD)
        self.client.post(reverse("referensi:pengajuan_aksi"), {"aksi": "setujui", "pilih": ids[:2]})
        self.client.post(reverse("referensi:pengajuan_aksi"), {"aksi": "tolak", "pilih": ids[2:], "catatan": "Data tidak jelas"})
        self.assertEqual(Perekrut.objects.filter(periode=self.p).count(), 2)
        self.assertEqual(PendaftaranPerekrut.objects.get(pk=ids[2]).status, "ditolak")
        # tidak bisa disetujui dua kali
        r = self.client.post(reverse("referensi:pengajuan_aksi"), {"aksi": "setujui", "pilih": ids[:1]}, follow=True)
        self.assertContains(r, "sudah disetujui")
        self.assertEqual(Perekrut.objects.filter(periode=self.p).count(), 2)

    def test_validasi_dobel_honeypot_dan_tutup(self):
        self.client.post(self.url, data())
        r = self.client.post(self.url, data(username="lain_lagi"))
        self.assertContains(r, "sudah terdaftar")
        r = self.client.post(self.url, data(no_wa="081255559999"))
        self.assertContains(r, "Username sudah dipakai")
        self.assertContains(self.client.post(self.url, data(no_wa="081255558888", username="ab", password="123")),
                            "4–30 karakter")
        self.client.post(self.url, data(no_wa="081255557777", username="bot_x", website="spam"))
        self.assertEqual(PendaftaranPerekrut.objects.count(), 1)
        self.s.buka_daftar_perekrut = False
        self.s.save()
        self.assertContains(self.client.get(self.url), "sedang ditutup")

    def test_hak_akses(self):
        buat_user("panitia", Peran.ANGGOTA, self.s)
        self.client.login(username="panitia", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("referensi:pengajuan")).status_code, 403)
        self.assertEqual(self.client.post(reverse("referensi:pengajuan_aksi"), {"aksi": "setujui"}).status_code, 403)

    def test_link_di_halaman_publik(self):
        self.assertContains(self.client.get(f"/s/{self.s.slug}/"), self.url)


class FormPerekrutAkunTest(TestCase):
    def setUp(self):
        self.s, self.p, *_ = siapkan_sekolah("alfa")
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)

    def test_tambah_perekrut_sekaligus_akun(self):
        r = self.client.get(reverse("referensi:tambah"))
        self.assertContains(r, "Buatkan akun login sekaligus")
        self.assertNotContains(r, "Keterangan apresiasi")
        r = self.client.post(reverse("referensi:tambah"), {"nama": "Bu Rina Guru BK", "kategori": "guru_bk_mitra",
                                                          "no_wa": "081266661111", "is_aktif": "on", "buat_akun": "on"},
                             follow=True)
        prk = Perekrut.objects.get(nama="Bu Rina Guru BK")
        self.assertEqual(prk.user.profil.peran, Peran.PEREKRUT)
        sandi = r.content.decode().split("Sandi awal: ")[1].split(" ")[0]
        self.client.logout()
        self.assertTrue(self.client.login(username=prk.user.username, password=sandi))

    def test_tanpa_akun_dan_form_ubah_tanpa_centang(self):
        self.client.post(reverse("referensi:tambah"), {"nama": "Tanpa Akun", "kategori": "alumni", "is_aktif": "on"})
        prk = Perekrut.objects.get(nama="Tanpa Akun")
        self.assertIsNone(prk.user)
        self.assertNotContains(self.client.get(reverse("referensi:ubah", args=[prk.pk])), "Buatkan akun login")


class TombolMasukDashboardTest(TestCase):
    def test_tombol_masuk_di_dashboard_perekrut(self):
        s, p, *_ = siapkan_sekolah("alfa")
        tanpa = Perekrut.objects.create(periode=p, nama="Tanpa Akun")
        self.assertContains(self.client.get(tanpa.path_dashboard), "membuatkan <strong>akun login</strong>")
        from .relawan import buat_akun_perekrut

        user, _ = buat_akun_perekrut(tanpa)
        r = self.client.get(tanpa.path_dashboard)
        self.assertContains(r, "Masuk untuk input siswa bawaan")
        self.assertContains(r, user.username)
        self.assertContains(r, reverse("akun:masuk") + "?next=" + reverse("insentif:bawaan"))


class PesanUndanganLoginTest(TestCase):
    def test_pesan_wa_menyertakan_login_tanpa_sandi(self):
        from apps.notifikasi.registry import pesan_undangan_perekrut

        from .relawan import buat_akun_perekrut

        s, p, *_ = siapkan_sekolah("alfa")
        prk = Perekrut.objects.create(periode=p, nama="Rahmad", no_wa="6281939700093")
        self.assertNotIn("username", pesan_undangan_perekrut(prk))
        user, sandi = buat_akun_perekrut(prk)
        isi = pesan_undangan_perekrut(prk)
        self.assertIn(f"username: {user.username}", isi)
        self.assertIn(reverse("akun:masuk"), isi)
        self.assertIn(prk.kode_ref, isi)
        self.assertNotIn(sandi, isi)
