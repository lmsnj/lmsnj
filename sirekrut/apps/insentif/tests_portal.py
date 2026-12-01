"""Akun perekrut: input siswa bawaan sendiri & kunci klaim (satu siswa satu pengklaim)."""
from django.test import TestCase
from django.urls import reverse

from apps.akun.models import Peran
from apps.calon.models import Calon
from apps.core.testing import PASSWORD, buat_user
from apps.pendaftaran.tests import siapkan_sekolah
from apps.referensi.models import Perekrut

from .models import JejakReferensi, KlaimInsentif


def data_siswa(**kw):
    d = {"nama": "Ahmad Fauzi", "nisn": "0012345678", "jenis_kelamin": "L", "asal_sekolah": "MTs Mitra",
         "kelas": "IX", "nama_wali": "Bapak Fauzi", "no_wa_wali": "081211112222", "persetujuan": "on"}
    d.update(kw)
    return d


class PortalPerekrutTest(TestCase):
    def setUp(self):
        self.s, self.p, self.rpl, self.tkj = siapkan_sekolah("alfa")
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.a = buat_user("rekrut_a", Peran.PEREKRUT, self.s, first_name="Andi")
        self.b = buat_user("rekrut_b", Peran.PEREKRUT, self.s, first_name="Bela")
        self.url = reverse("insentif:bawaan_tambah")

    def masuk(self, u):
        self.client.login(username=u, password=PASSWORD)

    def test_perekrut_input_dan_terkunci_untuk_orang_lain(self):
        self.masuk("rekrut_a")
        self.assertRedirects(self.client.get(reverse("core:beranda")), reverse("insentif:bawaan"))
        r = self.client.post(self.url, data_siswa(), follow=True)
        self.assertContains(r, "tercatat sebagai bawaan Anda")
        c = Calon.objects.get()
        pa = Perekrut.objects.get(user=self.a)
        self.assertEqual((c.perekrut, c.nisn, c.no_wa_wali), (pa, "0012345678", "6281211112222"))
        self.assertEqual(JejakReferensi.objects.get(calon=c).kanal, "input_perekrut")
        self.assertTrue(KlaimInsentif.objects.filter(calon=c, perekrut=pa).exists())
        # perekrut A input ulang → sudah miliknya
        self.assertContains(self.client.post(self.url, data_siswa()), "sudah tercatat sebagai bawaan Anda")
        # perekrut B: NISN sama (WA beda) → ditolak, nama pengklaim tidak dibuka
        self.client.logout()
        self.masuk("rekrut_b")
        r = self.client.post(self.url, data_siswa(no_wa_wali="081299990000", nama="Ahmad F."))
        self.assertContains(r, "sudah diklaim perekrut lain")
        self.assertNotContains(r, "Andi")
        # WA + nama sama, NISN beda → tetap dikenali sebagai siswa yang sama
        r = self.client.post(self.url, data_siswa(nisn="0099999999"))
        self.assertContains(r, "sudah diklaim perekrut lain")
        # nama mirip dari sekolah yang sama dengan nomor & NISN lain → diblokir untuk dicek panitia
        r = self.client.post(self.url, data_siswa(nisn="0088888888", no_wa_wali="081277776666", nama="Ahmad Fauzy"))
        self.assertContains(r, "nama mirip dari sekolah yang sama")
        self.assertEqual(Calon.objects.count(), 1)
        self.assertEqual(Calon.objects.get().perekrut, pa)

    def test_siswa_terdata_tanpa_perekrut_bisa_diklaim_sekali(self):
        c = Calon.objects.create(periode=self.p, nama="Siti Aminah", jenis_kelamin="P", no_wa_wali="081233334444",
                                 persetujuan_data=True)
        self.masuk("rekrut_a")
        r = self.client.post(self.url, data_siswa(nama="Siti Aminah", jenis_kelamin="P", no_wa_wali="081233334444",
                                                  nisn="0055555555"), follow=True)
        self.assertContains(r, "sudah terdata sebelumnya")
        c.refresh_from_db()
        self.assertEqual((c.perekrut.user, c.nisn), (self.a, "0055555555"))
        self.client.logout()
        self.masuk("rekrut_b")
        self.assertContains(self.client.post(self.url, data_siswa(nama="Siti Aminah", no_wa_wali="081233334444",
                                                                  nisn="0055555555")), "sudah diklaim")

    def test_panitia_biasa_tidak_bisa_memindahkan_klaim_admin_bisa(self):
        self.masuk("rekrut_a")
        self.client.post(self.url, data_siswa())
        c = Calon.objects.get()
        pb = Perekrut.objects.create(periode=self.p, nama="Perekrut B lain")
        buat_user("panitia", Peran.ANGGOTA, self.s)
        self.client.login(username="panitia", password=PASSWORD)
        r = self.client.get(reverse("calon:ubah", args=[c.pk]))
        self.assertTrue(r.context["form"].fields["perekrut"].disabled)
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.get(reverse("calon:ubah", args=[c.pk]))
        self.assertFalse(r.context["form"].fields["perekrut"].disabled)
        del pb

    def test_akses_perekrut_terbatas(self):
        self.masuk("rekrut_a")
        for nama in ("calon:list", "pendaftaran:list", "insentif:daftar", "referensi:list"):
            self.assertEqual(self.client.get(reverse(nama)).status_code, 403, nama)
        r = self.client.get(reverse("insentif:bawaan"))
        self.assertContains(r, "Siswa Bawaan Saya")
        self.assertNotContains(r, "Rencana Kerja")
        self.assertContains(r, Perekrut.objects.get(user=self.a).kode_ref)

    def test_admin_buat_akun_untuk_perekrut_lama(self):
        prk = Perekrut.objects.create(periode=self.p, nama="Ust. Hasan", no_wa="6281200001111")
        self.masuk("humas")
        r = self.client.post(reverse("referensi:buat_akun", args=[prk.pk]), follow=True)
        prk.refresh_from_db()
        self.assertIsNotNone(prk.user)
        self.assertEqual(prk.user.profil.peran, Peran.PEREKRUT)
        sandi = r.content.decode().split("Sandi awal: ")[1].split(" ")[0]
        self.client.logout()
        self.assertTrue(self.client.login(username=prk.user.username, password=sandi))
        self.client.post(self.url, data_siswa(nisn="0011111111", no_wa_wali="081200002222", nama="Budi"))
        self.assertEqual(Calon.objects.get(nama="Budi").perekrut, prk)
        self.assertEqual(Perekrut.objects.filter(user=prk.user).count(), 1)  # tidak membuat perekrut ganda

    def test_validasi_form(self):
        self.masuk("rekrut_a")
        r = self.client.post(self.url, data_siswa(nisn="123", persetujuan=""))
        self.assertContains(r, "NISN harus 10 digit")
        self.assertFalse(Calon.objects.exists())
