from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.akun.models import Peran
from apps.calon.models import Calon, StatusCalon
from apps.core.choices import JenisSumber
from apps.core.testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user
from apps.promosi.models import Sumber
from apps.promosi.tests import buat_calon, buat_sumber

from .models import Perekrut


def buat_perekrut(periode, nama="Pak Alumni", **kw):
    return Perekrut.objects.create(periode=periode, nama=nama, **kw)


class PerekrutModelTest(TestCase):
    def test_kode_token_dan_sumber_otomatis(self):
        p = buat_perekrut(buat_periode(buat_sekolah("alfa")))
        self.assertEqual(len(p.kode_ref), 6)
        self.assertGreaterEqual(len(p.token_dashboard), 30)
        self.assertEqual((p.sumber.jenis, p.sumber.nama, p.sumber.sekolah), (JenisSumber.REFERENSI, "Referensi – Pak Alumni", p.sekolah))
        self.assertEqual(p.path_minat, f"/s/alfa/minat/?ref={p.kode_ref}")
        # ganti nama / nonaktif ikut ke sumber, tanpa membuat sumber baru
        p.nama, p.is_aktif = "Bu Alumni", False
        p.save()
        self.assertEqual(Sumber.objects.count(), 1)
        p.sumber.refresh_from_db()
        self.assertEqual((p.sumber.nama, p.sumber.is_aktif), ("Referensi – Bu Alumni", False))

    def test_ganti_token(self):
        p = buat_perekrut(buat_periode(buat_sekolah()))
        lama = p.token_dashboard
        p.ganti_token()
        p.refresh_from_db()
        self.assertNotEqual(p.token_dashboard, lama)


class LinkReferensiPublikTest(TestCase):
    def setUp(self):
        cache.clear()
        self.sekolah = buat_sekolah("alfa")
        self.periode = buat_periode(self.sekolah)
        self.rpl = buat_jurusan(self.sekolah)
        self.perekrut = buat_perekrut(self.periode)

    def kirim(self, **kw):
        data = {"nama": "Ahmad", "jenis_kelamin": "L", "asal_sekolah": "MTs A", "jurusan_minat_1": self.rpl.pk,
                "nama_wali": "Wali", "no_wa_wali": "081234567890", "persetujuan_data": "on"}
        data.update(kw)
        return self.client.post(reverse("publik:minat", args=["alfa"]), data)

    def test_ref_mencatat_perekrut_dan_sumber_referensi(self):
        r = self.client.get(reverse("publik:minat", args=["alfa"]) + f"?ref={self.perekrut.kode_ref}")
        self.assertContains(r, f'value="{self.perekrut.kode_ref}"')
        self.kirim(ref=self.perekrut.kode_ref)
        c = Calon.objects.get()
        self.assertEqual((c.perekrut, c.sumber), (self.perekrut, self.perekrut.sumber))

    def test_src_didahulukan_untuk_sumber(self):
        brosur = buat_sumber(self.periode)
        self.kirim(ref=self.perekrut.kode_ref, src=brosur.kode_unik)
        c = Calon.objects.get()
        self.assertEqual((c.perekrut, c.sumber), (self.perekrut, brosur))

    def test_ref_nonaktif_atau_sekolah_lain_diabaikan(self):
        lain = buat_perekrut(buat_periode(buat_sekolah("beta")), "Orang Beta")
        self.kirim(ref=lain.kode_ref)
        self.perekrut.is_aktif = False
        self.perekrut.save()
        self.kirim(nama="Budi", no_wa_wali="081200001111", ref=self.perekrut.kode_ref)
        self.assertEqual(list(Calon.objects.values_list("perekrut", flat=True)), [None, None])

    def test_calon_lama_dilengkapi_perekrut(self):
        self.kirim()
        self.kirim(ref=self.perekrut.kode_ref)
        self.assertEqual(Calon.objects.get().perekrut, self.perekrut)


class DashboardPerekrutTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah("alfa")
        self.periode = buat_periode(self.sekolah)
        self.p = buat_perekrut(self.periode, keterangan_hadiah="Rp50.000 per calon daftar ulang")
        buat_calon(self.periode, "Ahmad Fauzi Rahman", "081211112222", perekrut=self.p, alamat_desa="Desa Rahasia",
                   status=StatusCalon.DAFTAR_ULANG)
        buat_calon(self.periode, "Siti Aminah", "081233334444", perekrut=self.p)
        buat_calon(self.periode, "Bukan Ajakan", "081255556666")

    def test_dashboard_tanpa_login_dan_tanpa_data_pribadi(self):
        r = self.client.get(self.p.path_dashboard)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow")
        self.assertContains(r, "Halo, Pak Alumni")
        self.assertContains(r, "Rp50.000 per calon daftar ulang")
        self.assertContains(r, "Ahmad")
        self.assertContains(r, "Daftar ulang ✓")
        self.assertNotContains(r, "Fauzi Rahman")   # hanya nama depan
        self.assertNotContains(r, "Bukan Ajakan")
        self.assertNotContains(r, "Desa Rahasia")
        for nomor in ("6281211112222", "0812-1111-2222", "081211112222"):
            self.assertNotContains(r, nomor)
        self.assertEqual((r.context["perekrut"].jml_calon, r.context["perekrut"].jml_daftar_ulang), (2, 1))

    def test_token_salah_nonaktif_atau_slug_lain_404(self):
        self.assertEqual(self.client.get(reverse("publik:perekrut_dashboard", args=["alfa", "ngawur"])).status_code, 404)
        buat_sekolah("beta")
        self.assertEqual(self.client.get(reverse("publik:perekrut_dashboard", args=["beta", self.p.token_dashboard])).status_code, 404)
        lama = self.p.path_dashboard
        self.p.ganti_token()
        self.assertEqual(self.client.get(lama).status_code, 404)
        self.p.is_aktif = False
        self.p.save()
        self.assertEqual(self.client.get(self.p.path_dashboard).status_code, 404)


class PerekrutPanelTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah()
        self.periode = buat_periode(self.sekolah)
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.sekolah)
        self.client.login(username="humas", password=PASSWORD)

    def test_tambah_perekrut_dan_detail(self):
        r = self.client.post(reverse("referensi:tambah"), {"nama": "Bu Wali", "kategori": "wali_santri",
                                                           "no_wa": "0813-1111-2222", "is_aktif": "on"})
        p = Perekrut.objects.get()
        self.assertRedirects(r, reverse("referensi:detail", args=[p.pk]))
        self.assertEqual((p.periode, p.no_wa), (self.periode, "6281311112222"))
        r = self.client.get(reverse("referensi:detail", args=[p.pk]))
        self.assertContains(r, f"?ref={p.kode_ref}")
        self.assertContains(r, p.token_dashboard)
        buka = reverse("notifikasi:buka", args=["perekrut_undangan", p.pk])
        self.assertContains(r, buka)
        self.assertTrue(self.client.get(buka).url.startswith("https://wa.me/6281311112222?text="))
        self.assertTrue(self.client.get(reverse("referensi:qr", args=[p.pk])).content.startswith(b"\x89PNG"))

    def test_papan_peringkat_urut_hasil(self):
        a = buat_perekrut(self.periode, "Sedikit")
        b = buat_perekrut(self.periode, "Juara")
        buat_calon(self.periode, "C1", "081200000001", perekrut=a)
        buat_calon(self.periode, "C2", "081200000002", perekrut=b, status=StatusCalon.MENDAFTAR)
        buat_calon(self.periode, "C3", "081200000003", perekrut=b)
        r = self.client.get(reverse("referensi:list"))
        self.assertEqual([p.nama for p in r.context["object_list"]], ["Juara", "Sedikit"])
        self.assertEqual((r.context["total_calon"], r.context["total_pendaftar"]), (3, 1))

    def test_filter_calon_per_perekrut(self):
        p = buat_perekrut(self.periode)
        buat_calon(self.periode, "Diajak", "081200000001", perekrut=p)
        buat_calon(self.periode, "Sendiri", "081200000002")
        r = self.client.get(reverse("calon:list") + f"?perekrut={p.pk}")
        self.assertEqual([c.nama for c in r.context["object_list"]], ["Diajak"])

    def test_ganti_token_dari_panel(self):
        p = buat_perekrut(self.periode)
        lama = p.token_dashboard
        self.client.post(reverse("referensi:ganti_token", args=[p.pk]))
        p.refresh_from_db()
        self.assertNotEqual(p.token_dashboard, lama)


class IsolasiDanHakAksesPerekrutTest(TestCase):
    def setUp(self):
        self.a, self.b = buat_sekolah("a"), buat_sekolah("b")
        self.pa, self.pb = buat_periode(self.a), buat_periode(self.b)
        buat_perekrut(self.pa, "Perekrut Alfa")
        self.perekrut_b = buat_perekrut(self.pb, "Perekrut Rahasia Beta")

    def test_isolasi(self):
        buat_user("humas_a", Peran.ADMIN_SEKOLAH, self.a)
        self.client.login(username="humas_a", password=PASSWORD)
        r = self.client.get(reverse("referensi:list"))
        self.assertContains(r, "Perekrut Alfa")
        self.assertNotContains(r, "Perekrut Rahasia Beta")
        for name in ("detail", "ubah", "hapus", "qr"):
            self.assertEqual(self.client.get(reverse(f"referensi:{name}", args=[self.perekrut_b.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("referensi:ganti_token", args=[self.perekrut_b.pk])).status_code, 404)

    def test_anggota_hanya_lihat(self):
        buat_user("panitia", Peran.ANGGOTA, self.a)
        self.client.login(username="panitia", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("referensi:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("referensi:tambah")).status_code, 403)
