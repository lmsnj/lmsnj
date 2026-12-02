import datetime
import io

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import Workbook, load_workbook

from apps.akun.models import Peran
from apps.core.testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user
from apps.promosi.models import SekolahAsal
from apps.promosi.tests import buat_calon, buat_sumber

from .excel import KOLOM_IMPORT
from .models import Calon, RiwayatFollowUp, StatusCalon, nama_mirip

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class NamaMiripTest(SimpleTestCase):
    def test_nama_mirip(self):
        self.assertTrue(nama_mirip("Ahmad Fauzi", "ahmad fauzi"))
        self.assertTrue(nama_mirip("Ahmad Fauzi", "Ahmad Fauzy"))
        self.assertTrue(nama_mirip("M. Rizki", "M Rizki Ramadhan"))
        self.assertFalse(nama_mirip("Ahmad Fauzi", "Siti Aminah"))
        self.assertFalse(nama_mirip("", "Siti"))


class FormMinatPublikTest(TestCase):
    def setUp(self):
        cache.clear()
        self.sekolah = buat_sekolah("alfa", nama="SMK Alfa", no_wa_humas="081299990000")
        self.periode = buat_periode(self.sekolah)
        self.rpl = buat_jurusan(self.sekolah)
        self.sumber = buat_sumber(self.periode, nama="Brosur Paiton")
        self.url = reverse("publik:minat", args=["alfa"])

    def data(self, **kw):
        d = {"nama": "Ahmad Fauzi", "jenis_kelamin": "L", "asal_sekolah": "MTs Contoh 1", "kelas": "IX",
             "jurusan_minat_1": self.rpl.pk, "nama_wali": "Bapak Fauzi", "no_wa_wali": "0812-3456-7890",
             "alamat_desa": "Karanganyar", "kecamatan": "Paiton", "persetujuan_data": "on",
             "src": self.sumber.kode_unik}
        d.update(kw)
        return d

    def test_get_dengan_src(self):
        r = self.client.get(self.url + f"?src={self.sumber.kode_unik}")
        self.assertContains(r, "SMK Alfa")
        self.assertContains(r, f'value="{self.sumber.kode_unik}"')
        self.assertContains(r, "UU No. 27 Tahun 2022")

    def test_kirim_mencatat_calon_dengan_sumber(self):
        sa = SekolahAsal.objects.create(sekolah=self.sekolah, nama="MTs Contoh 1")
        r = self.client.post(self.url, self.data(asal_sekolah="mts contoh 1"))
        self.assertRedirects(r, reverse("publik:minat_terima_kasih", args=["alfa"]))
        c = Calon.objects.get()
        self.assertEqual((c.sekolah, c.periode, c.sumber, c.status), (self.sekolah, self.periode, self.sumber, "baru"))
        self.assertEqual(c.no_wa_wali, "6281234567890")
        self.assertEqual((c.sekolah_asal, c.sekolah_asal_lain), (sa, ""))
        self.assertTrue(c.persetujuan_data)
        r = self.client.get(reverse("publik:minat_terima_kasih", args=["alfa"]))
        self.assertContains(r, "Terima kasih, Ahmad")
        self.assertContains(r, "https://wa.me/6281299990000")

    def test_nisn_nik_di_form_publik(self):
        self.assertContains(self.client.get(self.url), "NISN (10 digit)")
        self.client.post(self.url, self.data(nisn="0012345678"))
        c = Calon.objects.get()
        self.assertEqual(c.nisn, "0012345678")
        # NISN sama (WA & nama lain) → data lama dipakai, NIK dilengkapi
        cache.clear()
        self.client.post(self.url, self.data(nisn="0012345678", nik="3201010101010001", nama="Fauzi",
                                             no_wa_wali="081299998888"))
        c.refresh_from_db()
        self.assertEqual((Calon.objects.count(), c.nik), (1, "3201010101010001"))
        # WA sama & nama mirip tetapi NISN beda → siswa lain (kembar)
        cache.clear()
        self.client.post(self.url, self.data(nisn="0099999999", nama="Ahmad Fauza"))
        self.assertEqual(Calon.objects.count(), 2)
        r = self.client.post(self.url, self.data(nisn="123"))
        self.assertContains(r, "NISN terdiri dari 10 angka")

    def test_sekolah_asal_baru_disimpan_sebagai_teks(self):
        self.client.post(self.url, self.data(asal_sekolah="SMP Tidak Terdaftar"))
        c = Calon.objects.get()
        self.assertEqual((c.sekolah_asal, c.sekolah_asal_lain), (None, "SMP Tidak Terdaftar"))

    def test_persetujuan_wajib(self):
        d = self.data()
        d.pop("persetujuan_data")
        r = self.client.post(self.url, d)
        self.assertContains(r, "Persetujuan orang tua/wali wajib")
        self.assertFalse(Calon.objects.exists())

    def test_no_wa_tidak_valid(self):
        r = self.client.post(self.url, self.data(no_wa_wali="12345"))
        self.assertContains(r, "Nomor WhatsApp tidak valid")
        self.assertFalse(Calon.objects.exists())

    def test_honeypot_tidak_menyimpan(self):
        r = self.client.post(self.url, self.data(website="http://spam.example"))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Calon.objects.exists())

    def test_src_tidak_dikenal_atau_milik_sekolah_lain_diabaikan(self):
        lain = buat_sumber(buat_periode(buat_sekolah("beta")), nama="Sumber Beta")
        self.client.post(self.url, self.data(src=lain.kode_unik))
        self.client.post(self.url, self.data(nama="Budi", no_wa_wali="081200001111", src="ngawur"))
        self.assertEqual(list(Calon.objects.values_list("sumber", flat=True)), [None, None])
        self.assertTrue(all(c.sekolah == self.sekolah for c in Calon.objects.all()))

    def test_sumber_nonaktif_tidak_dicatat(self):
        self.sumber.is_aktif = False
        self.sumber.save()
        self.client.post(self.url, self.data())
        self.assertIsNone(Calon.objects.get().sumber)

    def test_isi_dua_kali_tidak_dobel(self):
        self.client.post(self.url, self.data(src=""))
        self.client.post(self.url, self.data(nama="Ahmad Fauzy", no_wa_wali="+62 812 3456 7890"))
        self.assertEqual(Calon.objects.count(), 1)
        c = Calon.objects.get()
        self.assertEqual(c.sumber, self.sumber)  # sumber dilengkapi dari pengisian kedua
        self.assertTrue(c.riwayat.filter(metode=RiwayatFollowUp.Metode.SISTEM).exists())

    def test_saudara_dengan_nomor_wali_sama_tetap_dicatat(self):
        self.client.post(self.url, self.data())
        self.client.post(self.url, self.data(nama="Siti Aminah", jenis_kelamin="P"))
        self.assertEqual(Calon.objects.count(), 2)

    def test_periode_belum_dibuka(self):
        self.periode.is_aktif = False
        self.periode.save()
        self.assertContains(self.client.get(self.url), "belum dibuka")
        self.client.post(self.url, self.data())
        self.assertFalse(Calon.objects.exists())

    def test_rate_limit(self):
        for i in range(10):
            self.client.post(self.url, self.data(nama=f"Anak {chr(65 + i)}{chr(70 + i)}x", no_wa_wali=f"0812000{i:05d}"))
        r = self.client.post(self.url, self.data(nama="Kesebelas", no_wa_wali="081299999999"))
        self.assertEqual(r.status_code, 429)
        self.assertEqual(Calon.objects.count(), 10)


class CalonPanelTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah()
        self.periode = buat_periode(self.sekolah)
        self.rpl = buat_jurusan(self.sekolah)
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.sekolah, first_name="Bu Humas")
        self.client.login(username="humas", password=PASSWORD)

    def test_input_calon_dan_deteksi_duplikat(self):
        data = {"nama": "Rina Wati", "jenis_kelamin": "P", "asal_sekolah": "MTs A", "kelas": "IX",
                "jurusan_minat_1": self.rpl.pk, "no_wa_wali": "085711112222", "petugas_followup": self.humas.pk,
                "persetujuan_data": "on"}
        r = self.client.post(reverse("calon:tambah"), data)
        c = Calon.objects.get()
        self.assertRedirects(r, reverse("calon:detail", args=[c.pk]))
        self.assertEqual((c.sekolah, c.periode, c.status), (self.sekolah, self.periode, "baru"))

        r = self.client.post(reverse("calon:tambah"), {**data, "nama": "Rina Wati S"})
        self.assertContains(r, "Kemungkinan data dobel")
        self.assertEqual(Calon.objects.count(), 1)
        r = self.client.post(reverse("calon:tambah"), {**data, "nama": "Rina Wati S", "abaikan_duplikat": "on"})
        self.assertEqual(Calon.objects.count(), 2)

    def test_simpan_dan_input_lagi(self):
        s = buat_sumber(self.periode)
        r = self.client.post(reverse("calon:tambah"), {
            "nama": "X", "jenis_kelamin": "L", "no_wa_wali": "081211110000", "sumber": s.pk,
            "persetujuan_data": "on", "simpan_lagi": "1"})
        self.assertRedirects(r, reverse("calon:tambah") + f"?sumber={s.pk}")

    def test_filter_dan_pencarian(self):
        s = buat_sumber(self.periode)
        buat_calon(self.periode, "Andi Kunjungan", "081200000001", sumber=s, kecamatan="Paiton")
        buat_calon(self.periode, "Budi Lain", "081200000002", status=StatusCalon.TERTARIK, kecamatan="Kraksaan")
        url = reverse("calon:list")
        self.assertQuerySetEqual(self.client.get(url + f"?sumber={s.pk}").context["object_list"],
                                 ["Andi Kunjungan"], transform=str)
        self.assertQuerySetEqual(self.client.get(url + "?status=tertarik").context["object_list"],
                                 ["Budi Lain"], transform=str)
        self.assertQuerySetEqual(self.client.get(url + "?kecamatan=paiton").context["object_list"],
                                 ["Andi Kunjungan"], transform=str)
        self.assertQuerySetEqual(self.client.get(url + "?q=0812-0000-0002").context["object_list"],
                                 ["Budi Lain"], transform=str)
        self.assertQuerySetEqual(self.client.get(url + "?sumber=kosong").context["object_list"],
                                 ["Budi Lain"], transform=str)

    def test_daftar_followup_hari_ini_dan_belum_dihubungi(self):
        hari_ini = timezone.localdate()
        jatuh_tempo = buat_calon(self.periode, "Jatuh Tempo", "081200000001", status="tertarik",
                                 tgl_followup_berikutnya=hari_ini)
        buat_calon(self.periode, "Besok", "081200000002", status="tertarik",
                   tgl_followup_berikutnya=hari_ini + datetime.timedelta(days=1))
        buat_calon(self.periode, "Sudah Selesai", "081200000003", status="daftar_ulang",
                   tgl_followup_berikutnya=hari_ini)
        lama = buat_calon(self.periode, "Terlupakan", "081200000004")
        Calon.objects.filter(pk=lama.pk).update(created_at=timezone.now() - datetime.timedelta(days=4))
        buat_calon(self.periode, "Baru Masuk", "081200000005")

        r = self.client.get(reverse("calon:list") + "?daftar=hari_ini")
        self.assertEqual([c.pk for c in r.context["object_list"]], [jatuh_tempo.pk])
        r = self.client.get(reverse("calon:list") + "?daftar=belum_dihubungi")
        self.assertEqual([c.pk for c in r.context["object_list"]], [lama.pk])
        self.assertEqual((r.context["jml_hari_ini"], r.context["jml_belum_dihubungi"]), (1, 1))

    def test_ubah_status_pipeline_tercatat_di_riwayat(self):
        c = buat_calon(self.periode)
        r = self.client.post(reverse("calon:status", args=[c.pk]), {"status": "tertarik", "dari": "pipeline"},
                             HTTP_HX_REQUEST="true")
        self.assertEqual(r.status_code, 204)
        self.assertEqual(r["HX-Trigger"], "calonBerubah")
        c.refresh_from_db()
        self.assertEqual((c.status, c.petugas_followup), ("tertarik", self.humas))
        rw = c.riwayat.get()
        self.assertEqual((rw.status_lama, rw.status_baru, rw.petugas, rw.metode), ("baru", "tertarik", self.humas, "ubah_status"))
        self.assertEqual(self.client.post(reverse("calon:status", args=[c.pk]), {"status": "x"}).status_code, 400)

    def test_ubah_status_lewat_form_juga_diaudit(self):
        c = buat_calon(self.periode, "Dewi", "081233334444", jenis_kelamin="P")
        self.client.post(reverse("calon:ubah", args=[c.pk]), {
            "nama": "Dewi", "jenis_kelamin": "P", "no_wa_wali": "081233334444", "status": "mendaftar",
            "persetujuan_data": "on"})
        c.refresh_from_db()
        self.assertEqual(c.status, "mendaftar")
        self.assertEqual(c.riwayat.get().status_baru, "mendaftar")

    def test_followup_pertama_otomatis_dihubungi(self):
        c = buat_calon(self.periode)
        besok = timezone.localdate() + datetime.timedelta(days=2)
        r = self.client.post(reverse("calon:followup", args=[c.pk]), {
            "metode": "wa", "hasil": "Wali minta brosur", "catatan": "", "status_baru": "",
            "tgl_followup_berikutnya": besok.isoformat()})
        self.assertRedirects(r, reverse("calon:detail", args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual((c.status, c.tgl_followup_berikutnya), ("dihubungi", besok))
        r = self.client.get(reverse("calon:detail", args=[c.pk]))
        self.assertContains(r, "Wali minta brosur")

    def test_tombol_wa_berisi_nama_dan_sekolah(self):
        c = buat_calon(self.periode, "Rudi", "081277778888", nama_wali="Pak Joko", jurusan_minat_1=self.rpl)
        r = self.client.get(reverse("calon:detail", args=[c.pk]))
        buka = reverse("notifikasi:buka", args=["calon_followup", c.pk])
        self.assertContains(r, buka)
        self.assertTrue(self.client.get(buka).url.startswith("https://wa.me/6281277778888?text="))
        self.assertIn("Rudi", r.context["pesan_wa"])
        self.assertIn(self.sekolah.nama, r.context["pesan_wa"])
        self.assertIn("Pak Joko", r.context["pesan_wa"])

    def test_pipeline(self):
        buat_calon(self.periode, "Di Kolom Tertarik", status="tertarik")
        r = self.client.get(reverse("calon:pipeline"))
        kolom = {k["status"]: k for k in r.context["kolom"]}
        self.assertEqual(len(kolom), 7)
        self.assertEqual(kolom["tertarik"]["jumlah"], 1)
        self.assertContains(r, "Di Kolom Tertarik")


class ImportExportTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah()
        self.periode = buat_periode(self.sekolah)
        self.rpl = buat_jurusan(self.sekolah)
        self.sumber = buat_sumber(self.periode)
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.sekolah)
        self.client.login(username="humas", password=PASSWORD)

    def berkas(self, baris):
        wb = Workbook()
        ws = wb.active
        ws.title = "Calon"
        ws.append([j for _, j in KOLOM_IMPORT])
        for b in baris:
            ws.append(b)
        buf = io.BytesIO()
        wb.save(buf)
        return SimpleUploadedFile("calon.xlsx", buf.getvalue(), content_type=XLSX)

    def baris(self, nama="Ani", jk="P", wa="081211112222", jurusan="RPL", src="", setuju="ya"):
        return [nama, jk, "MTs A", "IX", jurusan, "", "Wali Ani", wa, "", "Desa", "Paiton", "Probolinggo", src, "", setuju]

    def test_template(self):
        r = self.client.get(reverse("calon:import_template"))
        self.assertEqual(r["Content-Type"], XLSX)
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb["Calon"]["A1"].value, "Nama calon*")
        isi_petunjuk = [c.value for row in wb["Petunjuk"].iter_rows() for c in row]
        self.assertIn("RPL", isi_petunjuk)
        self.assertIn(self.sumber.kode_unik, isi_petunjuk)

    def test_import(self):
        buat_calon(self.periode, "Sudah Ada", "081299998888")
        f = self.berkas([
            self.baris("Ani", src=self.sumber.kode_unik.upper()),
            self.baris("Budi", "L", 81233334444),            # angka dari Excel, nol depan hilang
            self.baris("Sudah Ada", "L", "081299998888"),    # dobel dengan database
            self.baris("Ani Lagi", wa="081211112222"),       # dobel di dalam berkas (nama mirip "Ani")
            self.baris("Cici", setuju=""),                   # tanpa persetujuan
            self.baris("Dodi", "X", jurusan="ZZZ"),          # jenis kelamin & jurusan salah
            [None] * 15,                                     # baris kosong dilewati
        ])
        r = self.client.post(reverse("calon:import"), {"berkas": f})
        hasil = r.context["hasil"]
        self.assertEqual(hasil.dibuat, 2)
        self.assertEqual([b for b, _ in hasil.duplikat], [4, 5])
        self.assertEqual([b for b, _ in hasil.galat], [6, 7])
        self.assertIn("persetujuan", hasil.galat[0][1])
        ani = Calon.objects.get(nama="Ani")
        self.assertEqual((ani.sumber, ani.jurusan_minat_1, ani.sekolah, ani.persetujuan_data),
                         (self.sumber, self.rpl, self.sekolah, True))
        self.assertEqual(Calon.objects.get(nama="Budi").no_wa_wali, "6281233334444")

    def test_import_berkas_salah(self):
        r = self.client.post(reverse("calon:import"), {
            "berkas": SimpleUploadedFile("x.xlsx", b"bukan excel", content_type=XLSX)})
        self.assertContains(r, "tidak bisa dibaca")
        r = self.client.post(reverse("calon:import"), {"berkas": SimpleUploadedFile("x.csv", b"a,b")})
        self.assertContains(r, ".xlsx")

    def test_export_hanya_sekolah_sendiri_dan_ikut_filter(self):
        buat_calon(self.periode, "Calon Alfa Satu", "081200000001", status="tertarik")
        buat_calon(self.periode, "Calon Alfa Dua", "081200000002")
        buat_calon(buat_periode(buat_sekolah("beta")), "Calon Beta", "081200000003")
        r = self.client.get(reverse("calon:export") + "?status=tertarik")
        self.assertEqual(r["Content-Type"], XLSX)
        nama = [row[1] for row in load_workbook(io.BytesIO(r.content))["Calon"].iter_rows(min_row=2, values_only=True)]
        self.assertEqual(nama, ["Calon Alfa Satu"])


class HakAksesCalonTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah()
        self.periode = buat_periode(self.sekolah)
        self.calon = buat_calon(self.periode)

    def test_anggota_input_dan_followup_tapi_tidak_hapus_atau_export(self):
        buat_user("panitia", Peran.ANGGOTA, self.sekolah)
        self.client.login(username="panitia", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("calon:tambah")).status_code, 200)
        self.assertEqual(self.client.post(reverse("calon:status", args=[self.calon.pk]), {"status": "dihubungi"}).status_code, 302)
        r = self.client.post(reverse("calon:followup", args=[self.calon.pk]), {"metode": "telepon", "hasil": "ok"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client.post(reverse("calon:hapus", args=[self.calon.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("calon:export")).status_code, 403)
        self.assertEqual(self.client.get(reverse("calon:import")).status_code, 403)

    def test_kepsek_hanya_lihat(self):
        buat_user("kepsek", Peran.KEPALA_SEKOLAH, self.sekolah)
        self.client.login(username="kepsek", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("calon:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("calon:detail", args=[self.calon.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("calon:tambah")).status_code, 403)
        self.assertEqual(self.client.post(reverse("calon:status", args=[self.calon.pk]), {"status": "tertarik"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("calon:followup", args=[self.calon.pk]), {"metode": "wa"}).status_code, 403)


class IsolasiTenantCalonTest(TestCase):
    def setUp(self):
        self.a, self.b = buat_sekolah("a"), buat_sekolah("b")
        self.pa, self.pb = buat_periode(self.a), buat_periode(self.b)
        buat_calon(self.pa, "Calon Milik Alfa", "081200000001")
        self.calon_b = buat_calon(self.pb, "Calon Rahasia Beta", "081200000002")
        self.sumber_b = buat_sumber(self.pb)
        buat_user("humas_a", Peran.ADMIN_SEKOLAH, self.a)
        self.client.login(username="humas_a", password=PASSWORD)

    def test_tabel_dan_pipeline_hanya_milik_sendiri(self):
        for url in (reverse("calon:list"), reverse("calon:pipeline")):
            r = self.client.get(url)
            self.assertContains(r, "Calon Milik Alfa")
            self.assertNotContains(r, "Calon Rahasia Beta")

    def test_objek_sekolah_lain_404(self):
        for name in ("detail", "ubah", "hapus"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(f"calon:{name}", args=[self.calon_b.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("calon:status", args=[self.calon_b.pk]), {"status": "tertarik"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("calon:followup", args=[self.calon_b.pk]), {"metode": "wa"}).status_code, 404)
        self.calon_b.refresh_from_db()
        self.assertEqual(self.calon_b.status, "baru")

    def test_tidak_bisa_memakai_sumber_sekolah_lain(self):
        r = self.client.post(reverse("calon:tambah"), {
            "nama": "Curang", "jenis_kelamin": "L", "no_wa_wali": "081211110000", "sumber": self.sumber_b.pk,
            "persetujuan_data": "on"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Calon.objects.filter(nama="Curang").exists())

    def test_duplikat_tidak_lintas_sekolah(self):
        r = self.client.post(reverse("calon:tambah"), {
            "nama": "Calon Rahasia Beta", "jenis_kelamin": "L", "no_wa_wali": "081200000002", "persetujuan_data": "on"})
        self.assertEqual(r.status_code, 302)  # bukan dobel: beda sekolah
        self.assertNotContains(self.client.get(r.url), "Rahasia Beta</a>")


class SmokeCalonTest(TestCase):
    def test_halaman_render(self):
        s = buat_sekolah()
        p = buat_periode(s)
        c = buat_calon(p)
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        for url in [reverse("calon:list"), reverse("calon:pipeline"), reverse("calon:tambah"), reverse("calon:import"),
                    reverse("calon:detail", args=[c.pk]), reverse("calon:ubah", args=[c.pk]),
                    reverse("calon:hapus", args=[c.pk]), reverse("core:beranda"), "/s/sekolah-a/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
