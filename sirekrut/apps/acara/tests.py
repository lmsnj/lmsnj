import datetime

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.akun.models import Peran
from apps.calon.models import Calon, StatusCalon
from apps.core.choices import JenisSumber
from apps.core.testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user
from apps.promosi.models import Sumber
from apps.promosi.tests import buat_calon

from .layanan import tandai_hadir
from .models import Acara, PesertaAcara

HARI_INI = timezone.localdate


def buat_acara(periode, nama="Pelatihan Desain Grafis", tanggal=None, **kw):
    return Acara.objects.create(periode=periode, nama=nama, tanggal=tanggal or HARI_INI() + datetime.timedelta(days=7), **kw)


def data_form(rpl, **kw):
    d = {"nama": "Ahmad Fauzi", "jenis_kelamin": "L", "asal_sekolah": "MTs A", "jurusan_minat_1": rpl.pk,
         "nama_wali": "Wali", "no_wa_wali": "081234567890", "persetujuan_data": "on"}
    d.update(kw)
    return d


class AcaraModelTest(TestCase):
    def test_sumber_acara_otomatis(self):
        a = buat_acara(buat_periode(buat_sekolah()))
        self.assertEqual((a.sumber.jenis, a.sumber.nama, a.sumber.tanggal), (JenisSumber.ACARA, a.nama, a.tanggal))
        a.nama = "Lomba Coding"
        a.save()
        self.assertEqual(Sumber.objects.count(), 1)
        a.sumber.refresh_from_db()
        self.assertEqual(a.sumber.nama, "Lomba Coding")
        self.assertGreaterEqual(len(a.token_absensi), 16)

    def test_status_pendaftaran(self):
        p = buat_periode(buat_sekolah())
        self.assertTrue(buat_acara(p).pendaftaran_dibuka)
        self.assertFalse(buat_acara(p, "Lewat", tanggal=HARI_INI() - datetime.timedelta(days=1)).pendaftaran_dibuka)
        self.assertFalse(buat_acara(p, "Tertutup", is_publik=False).pendaftaran_dibuka)
        penuh = buat_acara(p, "Penuh", kuota_peserta=1)
        PesertaAcara.objects.create(acara=penuh, calon=buat_calon(p))
        self.assertTrue(penuh.is_penuh)
        self.assertEqual(penuh.sisa_kuota, 0)
        self.assertFalse(penuh.pendaftaran_dibuka)

    def test_hadir_menaikkan_status_minimal_tertarik(self):
        p = buat_periode(buat_sekolah())
        a = buat_acara(p)
        baru = PesertaAcara.objects.create(acara=a, calon=buat_calon(p, "Baru", "081200000001"))
        daftar = PesertaAcara.objects.create(acara=a, calon=buat_calon(p, "Daftar", "081200000002", status="mendaftar"))
        tandai_hadir(baru)
        tandai_hadir(daftar)
        baru.calon.refresh_from_db()
        daftar.calon.refresh_from_db()
        self.assertEqual((baru.calon.status, daftar.calon.status), ("tertarik", "mendaftar"))  # tidak diturunkan
        self.assertTrue(baru.calon.riwayat.filter(status_baru="tertarik").exists())
        self.assertIsNotNone(baru.waktu_hadir)
        tandai_hadir(baru, hadir=False)
        self.assertIsNone(baru.waktu_hadir)


class PendaftaranAcaraPublikTest(TestCase):
    def setUp(self):
        cache.clear()
        self.sekolah = buat_sekolah("alfa")
        self.periode = buat_periode(self.sekolah)
        self.rpl = buat_jurusan(self.sekolah)
        self.acara = buat_acara(self.periode, kuota_peserta=2, lokasi="Lab RPL")
        self.url = reverse("publik:acara_daftar", args=["alfa", self.acara.pk])

    def test_daftar_membuat_calon_dan_peserta(self):
        r = self.client.get(self.url)
        self.assertContains(r, "Pelatihan Desain Grafis")
        self.assertContains(r, "Sisa kuota: 2 dari 2")
        r = self.client.post(self.url, data_form(self.rpl))
        self.assertRedirects(r, reverse("publik:acara_terdaftar", args=["alfa", self.acara.pk]))
        c = Calon.objects.get()
        self.assertEqual((c.sumber, c.sekolah, c.periode), (self.acara.sumber, self.sekolah, self.periode))
        self.assertTrue(PesertaAcara.objects.filter(acara=self.acara, calon=c).exists())
        self.assertContains(self.client.get(r.url), "Pendaftaran berhasil, Ahmad")

    def test_calon_lama_dipakai_dan_tidak_dobel(self):
        lama = buat_calon(self.periode, "Ahmad Fauzi", "081234567890")
        self.client.post(self.url, data_form(self.rpl))
        self.client.post(self.url, data_form(self.rpl))
        self.assertEqual(Calon.objects.count(), 1)
        self.assertEqual(list(self.acara.peserta.values_list("calon", flat=True)), [lama.pk])
        lama.refresh_from_db()
        self.assertEqual(lama.sumber, self.acara.sumber)  # sumber dilengkapi

    def test_kuota_penuh_menolak(self):
        self.client.post(self.url, data_form(self.rpl))
        self.client.post(self.url, data_form(self.rpl, nama="Budi", no_wa_wali="081200001111"))
        r = self.client.post(self.url, data_form(self.rpl, nama="Cici", no_wa_wali="081200002222"))
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, "Kuota peserta sudah penuh", status_code=400)
        self.assertEqual(self.acara.peserta.count(), 2)

    def test_acara_tidak_publik_404_dan_daftar_publik(self):
        rahasia = buat_acara(self.periode, "Acara Internal", is_publik=False)
        self.assertEqual(self.client.get(reverse("publik:acara_daftar", args=["alfa", rahasia.pk])).status_code, 404)
        r = self.client.get(reverse("publik:acara_list", args=["alfa"]))
        self.assertContains(r, "Pelatihan Desain Grafis")
        self.assertNotContains(r, "Acara Internal")
        self.assertContains(self.client.get("/s/alfa/"), "Pelatihan Desain Grafis")

    def test_acara_sekolah_lain_tidak_bisa_diakses_lewat_slug_lain(self):
        buat_sekolah("beta")
        self.assertEqual(self.client.get(reverse("publik:acara_daftar", args=["beta", self.acara.pk])).status_code, 404)


class AbsensiQRTest(TestCase):
    def setUp(self):
        cache.clear()
        self.sekolah = buat_sekolah("alfa")
        self.periode = buat_periode(self.sekolah)
        self.rpl = buat_jurusan(self.sekolah)
        self.acara = buat_acara(self.periode, tanggal=HARI_INI())
        self.url = self.acara.path_absensi

    def test_peserta_terdaftar_hadir_dengan_no_wali(self):
        p = PesertaAcara.objects.create(acara=self.acara, calon=buat_calon(self.periode, "Ahmad Fauzi", "081234567890"))
        r = self.client.post(self.url, {"langkah": "cari", "no_wa_wali": "0812 3456 7890"})
        self.assertContains(r, "Selamat datang, Ahmad")
        p.refresh_from_db()
        self.assertTrue(p.hadir)

    def test_saudara_memilih_nama(self):
        p1 = PesertaAcara.objects.create(acara=self.acara, calon=buat_calon(self.periode, "Ahmad", "081234567890"))
        PesertaAcara.objects.create(acara=self.acara, calon=buat_calon(self.periode, "Siti", "081234567890"))
        r = self.client.post(self.url, {"langkah": "cari", "no_wa_wali": "081234567890"})
        self.assertContains(r, "Siapa yang hadir?")
        self.client.post(self.url, {"langkah": "pilih", "no_wa_wali": "6281234567890", "peserta": p1.pk})
        self.assertEqual(list(self.acara.peserta.filter(hadir=True).values_list("pk", flat=True)), [p1.pk])

    def test_pilih_peserta_dengan_nomor_lain_ditolak(self):
        p = PesertaAcara.objects.create(acara=self.acara, calon=buat_calon(self.periode, "Ahmad", "081234567890"))
        self.client.post(self.url, {"langkah": "pilih", "no_wa_wali": "081299999999", "peserta": p.pk})
        p.refresh_from_db()
        self.assertFalse(p.hadir)

    def test_walk_in_daftar_di_tempat(self):
        r = self.client.post(self.url, {"langkah": "cari", "no_wa_wali": "081277778888"})
        self.assertContains(r, "belum terdaftar")
        self.assertContains(r, 'value="6281277778888"')
        r = self.client.post(self.url, {"langkah": "daftar", **data_form(self.rpl, nama="Walk In", no_wa_wali="081277778888")})
        self.assertContains(r, "Selamat datang, Walk")
        p = self.acara.peserta.get()
        self.assertTrue(p.hadir)
        self.assertEqual(p.calon.status, StatusCalon.TERTARIK)

    def test_token_salah_404_dan_bukan_hari_h_ditutup(self):
        salah = reverse("publik:acara_hadir", args=["alfa", self.acara.pk, "token-salah"])
        self.assertEqual(self.client.get(salah).status_code, 404)
        besok = buat_acara(self.periode, "Besok")
        r = self.client.post(besok.path_absensi, {"langkah": "cari", "no_wa_wali": "081234567890"})
        self.assertContains(r, "hanya dibuka pada hari acara")

    def test_absensi_tetap_bisa_untuk_acara_tidak_publik(self):
        self.acara.is_publik = False
        self.acara.save()
        self.assertEqual(self.client.get(self.url).status_code, 200)


class AcaraPanelTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah()
        self.periode = buat_periode(self.sekolah)
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.sekolah)
        self.client.login(username="humas", password=PASSWORD)

    def test_buat_acara(self):
        tgl = (HARI_INI() + datetime.timedelta(days=10)).isoformat()
        r = self.client.post(reverse("acara:tambah"), {"nama": "Open House", "jenis": "open_house", "tanggal": tgl,
                                                       "jam_mulai": "08:00", "kuota_peserta": 0, "is_publik": "on"})
        a = Acara.objects.get()
        self.assertRedirects(r, reverse("acara:detail", args=[a.pk]))
        self.assertEqual((a.periode, a.sumber.jenis), (self.periode, "acara"))
        r = self.client.get(reverse("acara:detail", args=[a.pk]))
        self.assertContains(r, a.path_daftar)
        self.assertContains(self.client.get(reverse("acara:cetak", args=[a.pk, "hadir"])), "Scan untuk absensi hadir")
        self.assertTrue(self.client.get(reverse("acara:qr", args=[a.pk, "daftar"])).content.startswith(b"\x89PNG"))

    def test_petugas_centang_hadir_htmx(self):
        a = buat_acara(self.periode)
        p = PesertaAcara.objects.create(acara=a, calon=buat_calon(self.periode))
        r = self.client.post(reverse("acara:peserta_hadir", args=[p.pk]), {"hadir": "1"}, HTTP_HX_REQUEST="true")
        self.assertContains(r, "✓ Hadir")
        p.refresh_from_db()
        self.assertTrue(p.hadir)
        self.assertEqual(p.calon.riwayat.get(status_baru="tertarik").petugas, self.humas)

    def test_wa_terima_kasih_massal(self):
        a = buat_acara(self.periode)
        hadir = PesertaAcara.objects.create(acara=a, calon=buat_calon(self.periode, "Hadir", "081200000001"), hadir=True)
        PesertaAcara.objects.create(acara=a, calon=buat_calon(self.periode, "Absen", "081200000002"))
        r = self.client.get(reverse("acara:wa_terima_kasih", args=[a.pk]), follow=True)
        self.assertEqual(r.redirect_chain[-1][0], reverse("notifikasi:massal_pk", args=["terima_kasih_acara", a.pk]))
        self.assertContains(r, "Hadir")
        self.assertNotContains(r, "Absen")
        buka = reverse("notifikasi:buka", args=["peserta_terima_kasih", hadir.pk])
        self.assertContains(r, buka)
        r = self.client.get(buka)
        self.assertTrue(r.url.startswith("https://wa.me/6281200000001?text="))
        self.assertIn("Pelatihan%20Desain%20Grafis", r.url)
        hadir.refresh_from_db()
        self.assertIsNotNone(hadir.wa_terima_kasih_pada)
        self.assertTrue(hadir.calon.riwayat.filter(metode="wa", hasil__contains=a.nama).exists())
        self.client.get(buka)  # dibuka lagi: log bertambah, riwayat calon tidak dobel
        self.assertEqual(hadir.calon.riwayat.filter(metode="wa").count(), 1)
        from apps.notifikasi.models import LogPesan

        self.assertEqual(LogPesan.objects.filter(kode="terima_kasih_acara", status="link").count(), 2)


class IsolasiDanHakAksesAcaraTest(TestCase):
    def setUp(self):
        self.a, self.b = buat_sekolah("a"), buat_sekolah("b")
        self.pa, self.pb = buat_periode(self.a), buat_periode(self.b)
        buat_acara(self.pa, "Acara Alfa")
        self.acara_b = buat_acara(self.pb, "Acara Rahasia Beta")
        self.peserta_b = PesertaAcara.objects.create(acara=self.acara_b, calon=buat_calon(self.pb))

    def test_isolasi(self):
        buat_user("humas_a", Peran.ADMIN_SEKOLAH, self.a)
        self.client.login(username="humas_a", password=PASSWORD)
        r = self.client.get(reverse("acara:list"))
        self.assertContains(r, "Acara Alfa")
        self.assertNotContains(r, "Acara Rahasia Beta")
        for name in ("detail", "ubah", "hapus", "wa_terima_kasih"):
            self.assertEqual(self.client.get(reverse(f"acara:{name}", args=[self.acara_b.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("acara:cetak", args=[self.acara_b.pk, "hadir"])).status_code, 404)
        self.assertEqual(self.client.post(reverse("acara:peserta_hadir", args=[self.peserta_b.pk]), {"hadir": "1"}).status_code, 404)
        self.peserta_b.refresh_from_db()
        self.assertFalse(self.peserta_b.hadir)

    def test_anggota_panitia_bisa_absensi_tapi_tidak_kelola_acara(self):
        buat_user("panitia", Peran.ANGGOTA, self.b)
        self.client.login(username="panitia", password=PASSWORD)
        self.assertEqual(self.client.post(reverse("acara:peserta_hadir", args=[self.peserta_b.pk]), {"hadir": "1"}).status_code, 302)
        self.assertEqual(self.client.get(reverse("acara:wa_terima_kasih", args=[self.acara_b.pk]), follow=True)
                         .status_code, 200)
        self.assertEqual(self.client.get(reverse("acara:tambah")).status_code, 403)
        self.assertEqual(self.client.get(reverse("acara:ubah", args=[self.acara_b.pk])).status_code, 403)

    def test_kepsek_tidak_bisa_absensi(self):
        buat_user("kepsek", Peran.KEPALA_SEKOLAH, self.b)
        self.client.login(username="kepsek", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("acara:detail", args=[self.acara_b.pk])).status_code, 200)
        self.assertEqual(self.client.post(reverse("acara:peserta_hadir", args=[self.peserta_b.pk]), {"hadir": "1"}).status_code, 403)


class SmokeTahap4Test(TestCase):
    def test_halaman_render(self):
        s = buat_sekolah()
        p = buat_periode(s)
        a = buat_acara(p, tanggal=HARI_INI())
        from apps.referensi.tests import buat_perekrut

        pr = buat_perekrut(p)
        c = buat_calon(p, perekrut=pr)
        PesertaAcara.objects.create(acara=a, calon=c, hadir=True)
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        for url in [reverse("acara:list"), reverse("acara:tambah"), reverse("acara:detail", args=[a.pk]),
                    reverse("acara:ubah", args=[a.pk]), reverse("acara:hapus", args=[a.pk]),
                    reverse("acara:cetak", args=[a.pk, "daftar"]),
                    reverse("notifikasi:massal_pk", args=["terima_kasih_acara", a.pk]),
                    reverse("referensi:list"), reverse("referensi:tambah"), reverse("referensi:detail", args=[pr.pk]),
                    reverse("referensi:ubah", args=[pr.pk]), reverse("calon:detail", args=[c.pk]),
                    reverse("calon:tambah"), a.path_daftar, a.path_absensi, pr.path_dashboard,
                    reverse("publik:acara_list", args=[s.slug])]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
