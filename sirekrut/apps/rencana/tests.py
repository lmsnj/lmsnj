import datetime
from decimal import Decimal

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.akun.models import Peran
from apps.core.choices import JenisSumber
from apps.core.testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user
from apps.core.utils import daftar_bulan

from .generator import (
    buat_rencana, hitung_target_bulanan, hitung_target_sumber, jadwalkan_tugas, susun_pratinjau,
    total_calon_rencana, total_pendaftar_rencana,
)
from .models import TargetBulanan, TargetSumber, TemplatePetaJalan, Tugas

D = datetime.date


def template_default():
    return TemplatePetaJalan.objects.get(is_default=True)


def buat_tugas(periode, judul="Tugas uji", **kw):
    kw.setdefault("bulan", timezone.localdate().replace(day=1))
    return Tugas.objects.create(periode=periode, judul=judul, **kw)


class GeneratorTest(SimpleTestCase):
    """Angka harus sama dengan SPEC bag. 3."""

    def test_total_calon_dan_pendaftar(self):
        self.assertEqual(total_calon_rencana(200, Decimal("0.35"), Decimal("0.85")), 700)
        self.assertEqual(total_pendaftar_rencana(200, Decimal("0.85")), 235)
        self.assertEqual(total_calon_rencana(0, Decimal("0.35"), Decimal("0.85")), 0)

    def test_target_bulanan_sesuai_tabel_spec(self):
        bulan = daftar_bulan(D(2026, 12, 1), D(2027, 7, 1))
        hasil = {b: (c, p) for b, c, p in hitung_target_bulanan(bulan, 700, 235)}
        self.assertEqual(len(hasil), 8)
        self.assertEqual(hasil[D(2027, 1, 1)], (100, 20))
        self.assertEqual(hasil[D(2027, 3, 1)], (350, 70))
        self.assertEqual(hasil[D(2027, 5, 1)], (600, 170))
        self.assertEqual(hasil[D(2027, 7, 1)], (700, 235))
        self.assertEqual(hasil[D(2026, 12, 1)][0], 50)

    def test_target_bulanan_selalu_naik_dan_tepat_total(self):
        for n in range(1, 13):
            bulan = daftar_bulan(D(2027, 1, 1), D(2027, 1, 1).replace(month=n))
            hasil = hitung_target_bulanan(bulan, 333, 101)
            calon = [c for _, c, _ in hasil]
            self.assertEqual(calon, sorted(calon))
            self.assertEqual(hasil[-1][1:], (333, 101))

    def test_target_sumber_default(self):
        self.assertEqual(
            hitung_target_sumber(700),
            {JenisSumber.KUNJUNGAN: 300, JenisSumber.ACARA: 150, JenisSumber.REFERENSI: 150,
             JenisSumber.BROSUR: 50, JenisSumber.MEDSOS: 50},
        )

    def test_target_sumber_diskalakan_jumlah_tetap(self):
        for total in (1, 99, 450, 1003):
            self.assertEqual(sum(hitung_target_sumber(total).values()), total)


class JadwalTugasTest(TestCase):
    def test_template_default_ter_seed(self):
        t = template_default()
        self.assertEqual(t.daftar_tugas.count(), 22)

    def test_jadwal_des_jul(self):
        jadwal = {j.template_tugas.judul: j for j in jadwalkan_tugas(template_default().daftar_tugas.all(), D(2026, 12, 1), D(2027, 7, 1))}
        bentuk_tim = jadwal["Bentuk tim & bagi peran"]
        self.assertEqual((bentuk_tim.bulan, bentuk_tim.tgl_tenggat), (D(2026, 12, 1), D(2026, 12, 31)))
        kunjungan = jadwal["Kunjungan ke sekolah sasaran (sesuaikan jadwal Ramadan)"]
        self.assertEqual((kunjungan.bulan, kunjungan.tgl_tenggat), (D(2027, 2, 1), D(2027, 3, 31)))
        daftar_ulang = jadwal["Daftar ulang"]
        self.assertEqual((daftar_ulang.bulan, daftar_ulang.tgl_tenggat), (D(2027, 6, 1), D(2027, 7, 31)))

    def test_rentang_pendek_digeser_ke_bulan_mulai(self):
        jadwal = jadwalkan_tugas(template_default().daftar_tugas.all(), D(2027, 3, 1), D(2027, 7, 1))
        self.assertTrue(all(D(2027, 3, 1) <= j.bulan <= D(2027, 7, 1) for j in jadwal))
        self.assertTrue(all(j.tgl_tenggat <= D(2027, 7, 31) for j in jadwal))


class BuatRencanaTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah()
        self.periode = buat_periode(self.sekolah, target_total=0)

    def pratinjau(self, mulai=D(2026, 12, 1), selesai=D(2027, 7, 1)):
        return susun_pratinjau(self.periode, 200, None, mulai, selesai, template_default())

    def test_buat_rencana_lengkap(self):
        jumlah = buat_rencana(self.periode, self.pratinjau())
        self.assertEqual(jumlah, 22)
        self.periode.refresh_from_db()
        self.assertEqual(self.periode.target_total, 200)
        self.assertEqual(TargetBulanan.objects.filter(periode=self.periode).count(), 8)
        self.assertEqual(TargetSumber.objects.filter(periode=self.periode).count(), 5)
        self.assertTrue(Tugas.objects.filter(periode=self.periode, sekolah=self.sekolah).count() == 22)

    def test_dijalankan_ulang_tidak_duplikat(self):
        buat_rencana(self.periode, self.pratinjau())
        self.assertEqual(buat_rencana(self.periode, self.pratinjau()), 0)
        self.assertEqual(self.periode.tugas.count(), 22)
        self.assertEqual(self.periode.target_bulanan.count(), 8)

    def test_ganti_tugas_hanya_yang_belum(self):
        buat_rencana(self.periode, self.pratinjau())
        dikerjakan = self.periode.tugas.first()
        dikerjakan.status = Tugas.Status.PROSES
        dikerjakan.save()
        manual = buat_tugas(self.periode, "Tugas manual")
        jumlah = buat_rencana(self.periode, self.pratinjau(D(2027, 1, 1), D(2027, 6, 1)), ganti_tugas=True)
        self.assertEqual(jumlah, 21)
        self.assertTrue(Tugas.objects.filter(pk=dikerjakan.pk, status="proses").exists())
        self.assertTrue(Tugas.objects.filter(pk=manual.pk).exists())
        self.assertEqual(self.periode.tugas.count(), 23)
        self.assertEqual(self.periode.target_bulanan.count(), 6)

    def test_kuota_jurusan_sekolah_lain_diabaikan(self):
        lain = buat_jurusan(buat_sekolah("lain"))
        sendiri = buat_jurusan(self.sekolah, kode="TKJ")
        buat_rencana(self.periode, self.pratinjau(), kuota={str(sendiri.pk): 100, str(lain.pk): 100})
        self.assertEqual(list(self.periode.kuotajurusan_set.values_list("jurusan_id", "kuota")), [(sendiri.pk, 100)])


class IndikatorTugasTest(TestCase):
    def setUp(self):
        self.periode = buat_periode(buat_sekolah())
        self.hari_ini = timezone.localdate()

    def test_indikator(self):
        t = buat_tugas(self.periode, tgl_tenggat=self.hari_ini - datetime.timedelta(days=2))
        self.assertEqual((t.indikator, t.hari_terlambat), ("terlambat", 2))
        t.tgl_tenggat = self.hari_ini + datetime.timedelta(days=3)
        self.assertEqual(t.indikator, "mendekati")
        t.tgl_tenggat = self.hari_ini + datetime.timedelta(days=4)
        self.assertEqual(t.indikator, "normal")
        t.tgl_tenggat = self.hari_ini - datetime.timedelta(days=10)
        t.status = Tugas.Status.SELESAI
        self.assertEqual(t.indikator, "selesai")

    def test_selesai_pada(self):
        t = buat_tugas(self.periode)
        self.assertIsNone(t.selesai_pada)
        t.status = Tugas.Status.SELESAI
        t.save()
        self.assertIsNotNone(t.selesai_pada)
        t.status = Tugas.Status.PROSES
        t.save()
        self.assertIsNone(t.selesai_pada)

    def test_link_pengingat_wa(self):
        pj = buat_user("pj", Peran.ANGGOTA, self.periode.sekolah, first_name="Siti")
        pj.profil.no_wa = "0812-1111-2222"
        pj.profil.save()
        t = buat_tugas(self.periode, judul="Sebar brosur", penanggung_jawab=pj,
                       tgl_tenggat=self.hari_ini - datetime.timedelta(days=1))
        link = t.link_pengingat_wa
        self.assertTrue(link.startswith("https://wa.me/6281211112222?text="))
        self.assertIn("Sebar%20brosur", link)
        self.assertIn(self.periode.sekolah.nama.replace(" ", "%20"), link)


class AlurWizardTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah()
        self.periode = buat_periode(self.sekolah, target_total=0)
        self.rpl = buat_jurusan(self.sekolah, "RPL")
        self.tkj = buat_jurusan(self.sekolah, "TKJ", "Teknik Komputer dan Jaringan")
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.sekolah)
        self.client.login(username="humas", password=PASSWORD)

    def test_wizard_tiga_langkah(self):
        self.assertEqual(self.client.get(reverse("rencana:wizard")).status_code, 200)
        r = self.client.post(reverse("rencana:wizard"), {
            "target_total": 200, "total_calon": "",
            f"jurusan_{self.rpl.pk}": 100, f"jurusan_{self.tkj.pk}": 100,
        })
        self.assertRedirects(r, reverse("rencana:wizard_2"))
        r = self.client.post(reverse("rencana:wizard_2"), {
            "bulan_mulai": "2026-12", "bulan_selesai": "2027-07", "template": template_default().pk,
        })
        self.assertRedirects(r, reverse("rencana:wizard_3"))
        r = self.client.get(reverse("rencana:wizard_3"))
        self.assertContains(r, "700")
        self.assertContains(r, "235")
        self.assertContains(r, "Bentuk tim &amp; bagi peran")
        r = self.client.post(reverse("rencana:wizard_3"), {})
        self.assertRedirects(r, reverse("rencana:papan"))

        self.periode.refresh_from_db()
        self.assertEqual(self.periode.target_total, 200)
        self.assertEqual(self.periode.total_kuota, 200)
        self.assertEqual(self.periode.tugas.count(), 22)
        self.assertEqual(self.periode.target_bulanan.get(bulan=D(2027, 3, 1)).target_calon_kumulatif, 350)

        r = self.client.get(reverse("rencana:papan"))
        self.assertContains(r, "Desember 2026")
        self.assertContains(r, "Kirim surat izin kunjungan")
        r = self.client.get(reverse("rencana:papan") + "?tampilan=daftar")
        self.assertContains(r, "Kirim surat izin kunjungan")
        self.assertContains(self.client.get(reverse("rencana:target")), "Kunjungan ke MTs/SMP")

    def test_langkah_lompat_dialihkan_ke_awal(self):
        self.assertRedirects(self.client.get(reverse("rencana:wizard_2")), reverse("rencana:wizard"))
        self.assertRedirects(self.client.get(reverse("rencana:wizard_3")), reverse("rencana:wizard"))

    def test_bulan_selesai_sebelum_mulai_ditolak(self):
        self.client.post(reverse("rencana:wizard"), {"target_total": 200, f"jurusan_{self.rpl.pk}": 0, f"jurusan_{self.tkj.pk}": 0})
        r = self.client.post(reverse("rencana:wizard_2"), {
            "bulan_mulai": "2027-07", "bulan_selesai": "2026-12", "template": template_default().pk,
        })
        self.assertContains(r, "tidak boleh sebelum")

    def test_tanpa_periode_aktif(self):
        self.periode.is_aktif = False
        self.periode.save()
        self.assertRedirects(self.client.get(reverse("rencana:papan")), reverse("sekolah:periode_list"))
        self.assertRedirects(self.client.get(reverse("rencana:wizard")), reverse("sekolah:periode_list"))

    def test_ubah_target_manual(self):
        buat_rencana(self.periode, susun_pratinjau(self.periode, 200, None, D(2027, 1, 1), D(2027, 2, 1), template_default()))
        tb = list(self.periode.target_bulanan.all())
        ts = list(self.periode.target_sumber.all())
        data = {
            "bulanan-TOTAL_FORMS": len(tb), "bulanan-INITIAL_FORMS": len(tb),
            "sumber-TOTAL_FORMS": len(ts), "sumber-INITIAL_FORMS": len(ts),
        }
        for i, t in enumerate(tb):
            data.update({f"bulanan-{i}-id": t.pk, f"bulanan-{i}-target_calon_kumulatif": 111 * (i + 1),
                         f"bulanan-{i}-target_pendaftar_kumulatif": 11 * (i + 1)})
        for i, t in enumerate(ts):
            data.update({f"sumber-{i}-id": t.pk, f"sumber-{i}-target_calon": 10})
        r = self.client.post(reverse("rencana:target_ubah"), data)
        self.assertRedirects(r, reverse("rencana:target"))
        self.assertEqual(self.periode.target_bulanan.first().target_calon_kumulatif, 111)
        self.assertTrue(all(t.target_calon == 10 for t in self.periode.target_sumber.all()))


class TugasCrudDanStatusTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah()
        self.periode = buat_periode(self.sekolah)
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.sekolah)
        self.anggota = buat_user("anggota", Peran.ANGGOTA, self.sekolah)
        self.anggota2 = buat_user("anggota2", Peran.ANGGOTA, self.sekolah)
        self.kepsek = buat_user("kepsek", Peran.KEPALA_SEKOLAH, self.sekolah)
        self.tugas = buat_tugas(self.periode, "Tugas Anggota", penanggung_jawab=self.anggota)

    def test_humas_tambah_ubah_hapus(self):
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.post(reverse("rencana:tugas_tambah"), {
            "judul": "Rapat tim", "kategori": "persiapan", "bulan": "2027-01", "tgl_tenggat": "2027-01-15",
            "penanggung_jawab": self.anggota.pk, "status": "belum",
        })
        self.assertRedirects(r, reverse("rencana:papan"))
        t = Tugas.objects.get(judul="Rapat tim")
        self.assertEqual((t.periode, t.sekolah, t.bulan), (self.periode, self.sekolah, D(2027, 1, 1)))
        r = self.client.post(reverse("rencana:tugas_ubah", args=[t.pk]), {
            "judul": "Rapat tim besar", "kategori": "persiapan", "bulan": "2027-01", "status": "proses",
        })
        self.assertRedirects(r, reverse("rencana:papan"))
        t.refresh_from_db()
        self.assertEqual((t.judul, t.status), ("Rapat tim besar", "proses"))
        self.client.post(reverse("rencana:tugas_hapus", args=[t.pk]))
        self.assertFalse(Tugas.objects.filter(pk=t.pk).exists())

    def test_tenggat_sebelum_bulan_ditolak(self):
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.post(reverse("rencana:tugas_tambah"), {
            "judul": "X", "kategori": "persiapan", "bulan": "2027-03", "tgl_tenggat": "2027-01-01", "status": "belum",
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Tugas.objects.filter(judul="X").exists())

    def test_penanggung_jawab_harus_staf_sekolah_sendiri(self):
        orang_lain = buat_user("luar", Peran.ANGGOTA, buat_sekolah("lain"))
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.post(reverse("rencana:tugas_tambah"), {
            "judul": "Y", "kategori": "persiapan", "bulan": "2027-01", "status": "belum",
            "penanggung_jawab": orang_lain.pk,
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Tugas.objects.filter(judul="Y").exists())

    def test_status_htmx_oleh_penanggung_jawab(self):
        self.client.login(username="anggota", password=PASSWORD)
        r = self.client.post(reverse("rencana:tugas_status", args=[self.tugas.pk]), {"status": "selesai"},
                             HTTP_HX_REQUEST="true")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, f'id="tugas-{self.tugas.pk}"')
        self.tugas.refresh_from_db()
        self.assertEqual(self.tugas.status, "selesai")

    def test_status_checklist_mengembalikan_baris(self):
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.post(reverse("rencana:tugas_status", args=[self.tugas.pk]),
                             {"status": "selesai", "tampilan": "daftar"}, HTTP_HX_REQUEST="true")
        self.assertContains(r, "<tr")

    def test_status_tidak_valid(self):
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.post(reverse("rencana:tugas_status", args=[self.tugas.pk]), {"status": "ngawur"})
        self.assertEqual(r.status_code, 400)

    def test_anggota_lain_tidak_boleh_ubah(self):
        self.client.login(username="anggota2", password=PASSWORD)
        r = self.client.post(reverse("rencana:tugas_status", args=[self.tugas.pk]), {"status": "selesai"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.get(reverse("rencana:tugas_ubah", args=[self.tugas.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("rencana:tugas_tambah")).status_code, 403)
        self.assertEqual(self.client.post(reverse("rencana:tugas_hapus", args=[self.tugas.pk])).status_code, 403)
        # tetap bisa melihat papan
        self.assertContains(self.client.get(reverse("rencana:papan")), "Tugas Anggota")

    def test_penanggung_jawab_form_terbatas(self):
        self.client.login(username="anggota", password=PASSWORD)
        r = self.client.get(reverse("rencana:tugas_ubah", args=[self.tugas.pk]))
        self.assertContains(r, 'name="catatan"')
        self.assertNotContains(r, 'name="judul"')
        self.client.post(reverse("rencana:tugas_ubah", args=[self.tugas.pk]),
                         {"status": "proses", "catatan": "Sudah 3 sekolah", "judul": "Diubah"})
        self.tugas.refresh_from_db()
        self.assertEqual((self.tugas.status, self.tugas.catatan, self.tugas.judul), ("proses", "Sudah 3 sekolah", "Tugas Anggota"))

    def test_kepala_sekolah_hanya_lihat(self):
        self.client.login(username="kepsek", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("rencana:papan")).status_code, 200)
        self.assertEqual(self.client.get(reverse("rencana:target")).status_code, 200)
        self.assertEqual(self.client.post(reverse("rencana:tugas_status", args=[self.tugas.pk]), {"status": "selesai"}).status_code, 403)
        self.assertEqual(self.client.get(reverse("rencana:wizard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("rencana:target_ubah")).status_code, 403)

    def test_filter_tugas_saya(self):
        buat_tugas(self.periode, "Tugas Orang Lain", penanggung_jawab=self.anggota2)
        self.client.login(username="anggota", password=PASSWORD)
        r = self.client.get(reverse("rencana:papan") + "?pj=saya")
        self.assertContains(r, "Tugas Anggota")
        self.assertNotContains(r, "Tugas Orang Lain")


class IsolasiTenantRencanaTest(TestCase):
    def setUp(self):
        self.a = buat_sekolah("a", nama="SMK Alfa")
        self.b = buat_sekolah("b", nama="SMK Beta")
        self.pa = buat_periode(self.a)
        self.pb = buat_periode(self.b)
        self.tugas_a = buat_tugas(self.pa, "Tugas Rahasia Alfa")
        self.tugas_b = buat_tugas(self.pb, "Tugas Rahasia Beta")
        buat_rencana(self.pb, susun_pratinjau(self.pb, 999, None, D(2027, 1, 1), D(2027, 2, 1), None))
        buat_user("humas_a", Peran.ADMIN_SEKOLAH, self.a)
        self.client.login(username="humas_a", password=PASSWORD)

    def test_papan_dan_target_hanya_milik_sendiri(self):
        r = self.client.get(reverse("rencana:papan"))
        self.assertContains(r, "Tugas Rahasia Alfa")
        self.assertNotContains(r, "Tugas Rahasia Beta")
        r = self.client.get(reverse("rencana:target"))
        self.assertNotContains(r, "Kunjungan ke MTs/SMP")  # target milik B tidak tampil

    def test_objek_sekolah_lain_404(self):
        for url in [
            reverse("rencana:tugas_ubah", args=[self.tugas_b.pk]),
            reverse("rencana:tugas_hapus", args=[self.tugas_b.pk]),
        ]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
        r = self.client.post(reverse("rencana:tugas_status", args=[self.tugas_b.pk]), {"status": "selesai"})
        self.assertEqual(r.status_code, 404)
        self.tugas_b.refresh_from_db()
        self.assertEqual(self.tugas_b.status, "belum")

    def test_formset_target_tidak_bisa_ubah_milik_sekolah_lain(self):
        tb_b = self.pb.target_bulanan.first()
        buat_rencana(self.pa, susun_pratinjau(self.pa, 100, None, D(2027, 1, 1), D(2027, 1, 1), None))
        tb_a = self.pa.target_bulanan.first()
        ts_a = list(self.pa.target_sumber.all())
        data = {"bulanan-TOTAL_FORMS": 1, "bulanan-INITIAL_FORMS": 1,
                "bulanan-0-id": tb_b.pk, "bulanan-0-target_calon_kumulatif": 1, "bulanan-0-target_pendaftar_kumulatif": 1,
                "sumber-TOTAL_FORMS": len(ts_a), "sumber-INITIAL_FORMS": len(ts_a)}
        for i, t in enumerate(ts_a):
            data.update({f"sumber-{i}-id": t.pk, f"sumber-{i}-target_calon": t.target_calon})
        self.client.post(reverse("rencana:target_ubah"), data)
        tb_b.refresh_from_db()
        self.assertNotEqual(tb_b.target_calon_kumulatif, 1)
        self.assertTrue(tb_a.pk)

    def test_wizard_hanya_mengubah_periode_sendiri(self):
        self.client.post(reverse("rencana:wizard"), {"target_total": 150})
        self.client.post(reverse("rencana:wizard_2"), {"bulan_mulai": "2027-01", "bulan_selesai": "2027-03", "template": template_default().pk})
        self.client.post(reverse("rencana:wizard_3"), {})
        self.pa.refresh_from_db()
        self.pb.refresh_from_db()
        self.assertEqual(self.pa.target_total, 150)
        self.assertEqual(self.pb.target_total, 999)
        self.assertFalse(Tugas.objects.filter(periode=self.pb, template_tugas__isnull=False).exists())


class SmokeRencanaTest(TestCase):
    def test_halaman_render(self):
        s = buat_sekolah()
        p = buat_periode(s)
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        self.assertContains(self.client.get(reverse("rencana:papan")), "Buat Rencana Otomatis")
        self.assertContains(self.client.get(reverse("rencana:target")), "belum dibuat")
        buat_rencana(p, susun_pratinjau(p, 200, None, D(2026, 12, 1), D(2027, 7, 1), template_default()))
        t = p.tugas.first()
        for url in [reverse("rencana:papan"), reverse("rencana:target"), reverse("rencana:target_ubah"),
                    reverse("rencana:tugas_tambah"), reverse("rencana:tugas_ubah", args=[t.pk]),
                    reverse("rencana:tugas_hapus", args=[t.pk]), reverse("core:beranda")]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
