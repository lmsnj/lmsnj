import datetime

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.akun.models import Peran
from apps.calon.models import Calon, StatusCalon
from apps.core.choices import JenisSumber
from apps.core.testing import PASSWORD, buat_periode, buat_sekolah, buat_user

from .models import HURUF_KODE, SekolahAsal, Sumber


def buat_sumber(periode, nama="Brosur Gelombang 1", jenis=JenisSumber.BROSUR, **kw):
    return Sumber.objects.create(periode=periode, nama=nama, jenis=jenis, **kw)


def buat_calon(periode, nama="Calon Uji", no_wa="081200000001", **kw):
    kw.setdefault("jenis_kelamin", "L")
    kw.setdefault("persetujuan_data", True)
    return Calon.objects.create(periode=periode, nama=nama, no_wa_wali=no_wa, **kw)


class SumberModelTest(TestCase):
    def test_kode_unik_otomatis(self):
        p = buat_periode(buat_sekolah())
        kode = {buat_sumber(p, nama=f"S{i}").kode_unik for i in range(20)}
        self.assertEqual(len(kode), 20)
        for k in kode:
            self.assertEqual(len(k), 8)
            self.assertTrue(set(k) <= set(HURUF_KODE))

    def test_path_pelacakan(self):
        s = buat_sumber(buat_periode(buat_sekolah("smk-x")))
        self.assertEqual(s.path_pelacakan, f"/s/smk-x/minat/?src={s.kode_unik}")
        self.assertEqual(s.sekolah.slug, "smk-x")


class SumberViewTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah("alfa", nama="SMK Alfa")
        self.periode = buat_periode(self.sekolah)
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.sekolah)
        self.client.login(username="humas", password=PASSWORD)

    def test_buat_sumber_lalu_qr_dan_cetak(self):
        sa = SekolahAsal.objects.create(sekolah=self.sekolah, nama="MTs Contoh 1")
        r = self.client.post(reverse("promosi:sumber_tambah"), {
            "jenis": "kunjungan", "nama": "Kunjungan MTs Contoh 1", "sekolah_asal": sa.pk,
            "tanggal": "2027-02-12", "biaya": 150000, "is_aktif": "on",
        })
        s = Sumber.objects.get()
        self.assertRedirects(r, reverse("promosi:sumber_detail", args=[s.pk]))
        self.assertEqual((s.periode, s.sekolah, s.sekolah_asal), (self.periode, self.sekolah, sa))

        r = self.client.get(reverse("promosi:sumber_qr", args=[s.pk]))
        self.assertEqual(r["Content-Type"], "image/png")
        self.assertTrue(r.content.startswith(b"\x89PNG"))

        r = self.client.get(reverse("promosi:sumber_cetak", args=[s.pk]))
        self.assertContains(r, "Scan untuk info pendaftaran")
        self.assertContains(r, "SMK Alfa")
        self.assertContains(r, "data:image/png;base64,")
        self.assertContains(r, f"/s/alfa/minat/?src={s.kode_unik}")

    @override_settings(SITE_URL="https://sirekrut.contoh.id")
    def test_site_url_dipakai_di_qr(self):
        s = buat_sumber(self.periode)
        r = self.client.get(reverse("promosi:sumber_detail", args=[s.pk]))
        self.assertContains(r, f"https://sirekrut.contoh.id/s/alfa/minat/?src={s.kode_unik}")
        self.assertNotContains(r, "127.0.0.1</strong>")

    def test_daftar_sumber_hitung_calon_dan_biaya(self):
        s = buat_sumber(self.periode, biaya=100000)
        buat_calon(self.periode, "A", "081200000001", sumber=s)
        buat_calon(self.periode, "B", "081200000002", sumber=s, status=StatusCalon.MENDAFTAR)
        r = self.client.get(reverse("promosi:sumber_list"))
        baris = r.context["object_list"][0]
        self.assertEqual((baris.jml_calon, baris.jml_pendaftar, baris.biaya_per_calon), (2, 1, 50000))
        self.assertContains(r, "Rp50.000")

    def test_sekolah_asal_nama_ganda_ditolak(self):
        self.client.post(reverse("promosi:sekolahasal_tambah"), {"nama": "MTs A", "jenjang": "MTs", "prioritas": "tinggi"})
        r = self.client.post(reverse("promosi:sekolahasal_tambah"), {"nama": "mts a", "jenjang": "MTs", "prioritas": "tinggi"})
        self.assertContains(r, "sudah ada")
        self.assertEqual(SekolahAsal.objects.count(), 1)

    def test_pk_besar_tidak_berpemisah_ribuan_di_url(self):
        """Regresi: {{ obj.pk }} dilokalisasi menjadi 1.234 dan merusak link filter."""
        s = buat_sumber(self.periode, id=1234)
        r = self.client.get(reverse("promosi:sumber_list"))
        self.assertContains(r, "?sumber=1234")
        self.assertNotContains(r, "?sumber=1.234")


class IsolasiTenantPromosiTest(TestCase):
    def setUp(self):
        self.a = buat_sekolah("a")
        self.b = buat_sekolah("b")
        self.pa, self.pb = buat_periode(self.a), buat_periode(self.b)
        self.sumber_b = buat_sumber(self.pb, nama="Sumber Rahasia Beta")
        self.sa_b = SekolahAsal.objects.create(sekolah=self.b, nama="MTs Rahasia Beta")
        buat_sumber(self.pa, nama="Sumber Alfa")
        buat_user("humas_a", Peran.ADMIN_SEKOLAH, self.a)
        self.client.login(username="humas_a", password=PASSWORD)

    def test_daftar_hanya_milik_sendiri(self):
        r = self.client.get(reverse("promosi:sumber_list"))
        self.assertContains(r, "Sumber Alfa")
        self.assertNotContains(r, "Sumber Rahasia Beta")
        self.assertNotContains(self.client.get(reverse("promosi:sekolahasal_list")), "MTs Rahasia Beta")

    def test_objek_sekolah_lain_404(self):
        for name in ("sumber_detail", "sumber_ubah", "sumber_hapus", "sumber_qr", "sumber_cetak"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(f"promosi:{name}", args=[self.sumber_b.pk])).status_code, 404)
        for name in ("sekolahasal_ubah", "sekolahasal_hapus"):
            self.assertEqual(self.client.get(reverse(f"promosi:{name}", args=[self.sa_b.pk])).status_code, 404)

    def test_tidak_bisa_tautkan_sekolah_asal_milik_lain(self):
        r = self.client.post(reverse("promosi:sumber_tambah"), {
            "jenis": "kunjungan", "nama": "Curang", "sekolah_asal": self.sa_b.pk, "biaya": 0,
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Sumber.objects.filter(nama="Curang").exists())


class HakAksesPromosiTest(TestCase):
    def test_anggota_dan_kepsek_hanya_lihat(self):
        s = buat_sekolah()
        p = buat_periode(s)
        sumber = buat_sumber(p)
        for username, peran in (("panitia", Peran.ANGGOTA), ("kepsek", Peran.KEPALA_SEKOLAH)):
            buat_user(username, peran, s)
            self.client.login(username=username, password=PASSWORD)
            with self.subTest(peran=peran):
                self.assertEqual(self.client.get(reverse("promosi:sumber_list")).status_code, 200)
                self.assertEqual(self.client.get(reverse("promosi:sumber_cetak", args=[sumber.pk])).status_code, 200)
                self.assertEqual(self.client.get(reverse("promosi:sumber_tambah")).status_code, 403)
                self.assertEqual(self.client.get(reverse("promosi:sekolahasal_tambah")).status_code, 403)
            self.client.logout()


class SmokePromosiTest(TestCase):
    def test_halaman_render(self):
        s = buat_sekolah()
        p = buat_periode(s)
        sumber = buat_sumber(p, tanggal=datetime.date(2027, 2, 1))
        sa = SekolahAsal.objects.create(sekolah=s, nama="MTs X", no_wa_kontak="6281234567890")
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        for url in [reverse("promosi:sumber_list"), reverse("promosi:sumber_tambah"),
                    reverse("promosi:sumber_detail", args=[sumber.pk]), reverse("promosi:sumber_ubah", args=[sumber.pk]),
                    reverse("promosi:sumber_hapus", args=[sumber.pk]), reverse("promosi:sekolahasal_list"),
                    reverse("promosi:sekolahasal_tambah"), reverse("promosi:sekolahasal_ubah", args=[sa.pk]),
                    reverse("promosi:sekolahasal_list") + "?urut=calon"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
