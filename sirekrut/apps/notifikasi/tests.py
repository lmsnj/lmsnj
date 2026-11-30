import datetime
import io
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.akun.models import Peran
from apps.calon.models import Calon
from apps.core.testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user
from apps.pendaftaran import layanan as layanan_daftar
from apps.pendaftaran.tests import buat_pendaftaran, siapkan_sekolah
from apps.promosi.tests import buat_calon
from apps.rencana.models import Tugas

from . import gateway
from .models import LogPesan, TemplatePesan
from .pengingat import buat_pengingat_semua
from .wa import antrikan, isi_template, proses_antrian

SUKSES = (200, '{"status": true}')


def aktifkan_gateway(sekolah, **kw):
    sekolah.wa_mode, sekolah.wa_token = "gateway", "token-rahasia"
    for k, v in kw.items():
        setattr(sekolah, k, v)
    sekolah.save()
    return sekolah


class TemplatePesanTest(TestCase):
    def test_bawaan_kustom_dan_placeholder_hilang(self):
        a, b = buat_sekolah("a", nama="SMK Alfa"), buat_sekolah("b", nama="SMK Beta")
        teks = isi_template(a, "ke_humas", nama="Ahmad")
        self.assertEqual(teks, "Halo Humas SMK Alfa, saya Ahmad sudah mengisi form minat. Saya ingin bertanya tentang pendaftaran.")
        TemplatePesan.objects.create(sekolah=a, kode="ke_humas", isi="Assalamu'alaikum {sekolah}, saya {nama}. {tidak_ada}")
        self.assertEqual(isi_template(a, "ke_humas", nama="Ahmad"), "Assalamu'alaikum SMK Alfa, saya Ahmad.")
        self.assertTrue(isi_template(b, "ke_humas", nama="X").startswith("Halo Humas SMK Beta"))  # tidak bocor

    def test_panel_ubah_template(self):
        s = buat_sekolah()
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        url = reverse("notifikasi:template_ubah", args=["followup"])
        r = self.client.get(url)
        self.assertContains(r, "Ahmad Fauzi")  # pratinjau data contoh
        r = self.client.post(url, {"isi": "Halo {wali {nama}"})
        self.assertContains(r, "tidak seimbang")
        self.assertRedirects(self.client.post(url, {"isi": "Halo {wali}, ini {sekolah}"}), reverse("notifikasi:template_list"))
        self.assertEqual(TemplatePesan.objects.get(sekolah=s, kode="followup").isi, "Halo {wali}, ini {sekolah}")
        self.assertContains(self.client.get(reverse("notifikasi:template_list")), "Diubah")
        self.client.post(url, {"kembalikan": "1"})
        self.assertFalse(TemplatePesan.objects.exists())
        self.assertEqual(self.client.get(reverse("notifikasi:template_ubah", args=["ngawur"])).status_code, 404)

    def test_anggota_tidak_bisa_atur_wa(self):
        s = buat_sekolah()
        buat_user("panitia", Peran.ANGGOTA, s)
        self.client.login(username="panitia", password=PASSWORD)
        for url in (reverse("notifikasi:pengaturan"), reverse("notifikasi:template_list")):
            self.assertEqual(self.client.get(url).status_code, 403)


class ModeLinkTest(TestCase):
    def setUp(self):
        self.s = buat_sekolah()
        self.p = buat_periode(self.s)
        self.calon = buat_calon(self.p, "Rudi", "081277778888", nama_wali="Pak Joko")
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)

    def test_buka_mencatat_log_dan_mengarahkan(self):
        r = self.client.get(reverse("notifikasi:buka", args=["calon_followup", self.calon.pk]))
        self.assertTrue(r.url.startswith("https://wa.me/6281277778888?text="))
        log = LogPesan.objects.get()
        self.assertEqual((log.mode, log.status, log.kode, log.terkait, log.dibuat_oleh, log.sekolah),
                         ("link", "link", "followup", self.calon, self.humas, self.s))
        self.assertIn("Pak Joko", log.isi)

    def test_kirim_gateway_ditolak_di_mode_link(self):
        self.assertEqual(self.client.post(reverse("notifikasi:kirim", args=["calon_followup", self.calon.pk])).status_code, 403)

    def test_isolasi_dan_izin(self):
        lain = buat_calon(buat_periode(buat_sekolah("b")), "Orang Lain", "081200000009")
        self.assertEqual(self.client.get(reverse("notifikasi:buka", args=["calon_followup", lain.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("notifikasi:buka", args=["ngawur", 1])).status_code, 404)
        self.client.logout()
        buat_user("kepsek", Peran.KEPALA_SEKOLAH, self.s)
        self.client.login(username="kepsek", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("notifikasi:buka", args=["calon_followup", self.calon.pk])).status_code, 403)
        self.assertNotContains(self.client.get(reverse("calon:detail", args=[self.calon.pk])), "notifikasi/buka")


class ModeGatewayTest(TestCase):
    def setUp(self):
        cache.clear()
        self.s = aktifkan_gateway(buat_sekolah(), wa_jeda_detik=20)
        self.p = buat_periode(self.s)
        self.calon = buat_calon(self.p)
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)

    def test_tombol_menjadi_antrian_berjeda(self):
        r = self.client.get(reverse("calon:detail", args=[self.calon.pk]))
        self.assertContains(r, reverse("notifikasi:kirim", args=["calon_followup", self.calon.pk]))
        self.assertContains(r, "(otomatis)")
        for _ in range(3):
            r = self.client.post(reverse("notifikasi:kirim", args=["calon_followup", self.calon.pk]), HTTP_HX_REQUEST="true")
            self.assertContains(r, "Masuk antrian")
        jadwal = list(LogPesan.objects.order_by("pk").values_list("dijadwalkan", flat=True))
        self.assertEqual([(b - a).total_seconds() for a, b in zip(jadwal, jadwal[1:])], [20.0, 20.0])

    @mock.patch("apps.notifikasi.gateway.kirim_http", return_value=SUKSES)
    def test_proses_antrian_fonnte(self, http):
        antrikan(self.s, "0812-1111-2222", "Halo")
        self.assertEqual(proses_antrian(), (1, 0, 0))
        url, data, headers = http.call_args.args
        self.assertEqual((url, data, headers), ("https://api.fonnte.com/send",
                                                {"target": "6281211112222", "message": "Halo"},
                                                {"Authorization": "token-rahasia"}))
        log = LogPesan.objects.get()
        self.assertEqual((log.status, log.percobaan), ("terkirim", 1))
        self.assertIsNotNone(log.waktu_kirim)

    @mock.patch("apps.notifikasi.gateway.kirim_http", return_value=SUKSES)
    def test_wablas_butuh_url(self, http):
        self.s.wa_gateway = "wablas"
        self.s.save()
        antrikan(self.s, "081211112222", "Halo")
        proses_antrian()
        self.assertIn("URL server Wablas", LogPesan.objects.get().galat)
        self.s.wa_gateway_url = "https://solo.wablas.com/"
        self.s.save()
        LogPesan.objects.update(dijadwalkan=timezone.now())
        proses_antrian()
        self.assertEqual(http.call_args.args[0], "https://solo.wablas.com/api/send-message")

    @mock.patch("apps.notifikasi.gateway.kirim_http", return_value=(401, '{"status": false, "reason": "token invalid"}'))
    def test_gagal_dicoba_ulang_lalu_gagal(self, http):
        antrikan(self.s, "081211112222", "Halo")
        for _ in range(3):
            proses_antrian()
            LogPesan.objects.filter(status="antri").update(dijadwalkan=timezone.now())
        log = LogPesan.objects.get()
        self.assertEqual((log.status, log.percobaan), ("gagal", 3))
        self.assertIn("token invalid", log.galat)
        # kirim ulang dari panel
        self.client.post(reverse("notifikasi:log_aksi", args=[log.pk, "ulang"]))
        log.refresh_from_db()
        self.assertEqual((log.status, log.percobaan), ("antri", 0))

    @mock.patch("apps.notifikasi.gateway.kirim_http", side_effect=gateway.GalatGateway("timeout"))
    def test_koneksi_putus_ditunda(self, http):
        antrikan(self.s, "081211112222", "Halo")
        self.assertEqual(proses_antrian(), (0, 0, 1))
        self.assertGreater(LogPesan.objects.get().dijadwalkan, timezone.now())

    @mock.patch("apps.notifikasi.gateway.kirim_http", return_value=SUKSES)
    def test_batas_harian(self, http):
        self.s.wa_batas_harian = 2
        self.s.save()
        for i in range(3):
            antrikan(self.s, f"08121111222{i}", "Halo")
        LogPesan.objects.update(dijadwalkan=timezone.now())
        self.assertEqual(proses_antrian(), (2, 0, 1))
        ditunda = LogPesan.objects.get(status="antri")
        self.assertEqual(timezone.localtime(ditunda.dijadwalkan).date(), timezone.localdate() + datetime.timedelta(days=1))

    @mock.patch("apps.notifikasi.gateway.kirim_http", return_value=SUKSES)
    def test_langganan_habis_menghentikan_pengiriman(self, http):
        antrikan(self.s, "081211112222", "Halo")
        self.s.tgl_berakhir_langganan = timezone.localdate() - datetime.timedelta(days=1)
        self.s.save()
        proses_antrian()
        self.assertEqual(LogPesan.objects.get().status, "batal")
        http.assert_not_called()

    @mock.patch("apps.notifikasi.gateway.kirim_http", return_value=SUKSES)
    def test_perintah_kirim_wa(self, http):
        antrikan(self.s, "081211112222", "Halo")
        keluaran = io.StringIO()
        call_command("kirim_wa", "--tanpa-jeda", stdout=keluaran)
        self.assertEqual(LogPesan.objects.get().status, "terkirim")
        self.assertIn("Terkirim 1, gagal 0, ditunda 0.", keluaran.getvalue())

    def test_otomatis_sambutan_minat_dan_konfirmasi_daftar(self):
        rpl = buat_jurusan(self.s)
        self.client.logout()
        self.client.post(reverse("publik:minat", args=[self.s.slug]), {
            "nama": "Calon Baru", "jenis_kelamin": "L", "asal_sekolah": "MTs A", "jurusan_minat_1": rpl.pk,
            "nama_wali": "Wali Baru", "no_wa_wali": "081233330000", "persetujuan_data": "on"})
        log = LogPesan.objects.get(kode="sambutan_minat")
        self.assertEqual((log.tujuan, log.status), ("6281233330000", "antri"))
        self.assertIn("Wali Baru", log.isi)
        # isi ulang (dobel) tidak mengirim sambutan lagi
        self.client.post(reverse("publik:minat", args=[self.s.slug]), {
            "nama": "Calon Baru", "jenis_kelamin": "L", "asal_sekolah": "MTs A", "jurusan_minat_1": rpl.pk,
            "nama_wali": "Wali Baru", "no_wa_wali": "081233330000", "persetujuan_data": "on"})
        self.assertEqual(LogPesan.objects.filter(kode="sambutan_minat").count(), 1)

    def test_konfirmasi_daftar_otomatis(self):
        s, p, *_ = siapkan_sekolah("gw")
        aktifkan_gateway(s)
        d = layanan_daftar.kirim_pendaftaran(buat_pendaftaran(p))
        log = LogPesan.objects.get(kode="konfirmasi_daftar")
        self.assertIn(d.no_pendaftaran, log.isi)


class KirimMassalTest(TestCase):
    def setUp(self):
        self.s, self.p, *_ = siapkan_sekolah("alfa")
        for i, st in enumerate(["diterima", "diterima", "daftar_ulang"]):
            buat_pendaftaran(self.p, f"Siswa {i}", status=st, no_pendaftaran=f"SPMB-2027-000{i}", berkas=False,
                             no_wa_utama=f"62812000000{i}")
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)
        self.url = reverse("notifikasi:massal", args=["daftar_ulang"])

    def test_mode_link_daftar_tombol(self):
        r = self.client.get(self.url)
        self.assertContains(r, "Siswa 0")
        self.assertNotContains(r, "Siswa 2")  # sudah daftar ulang
        self.assertEqual(self.client.post(self.url).status_code, 403)

    def test_mode_gateway_antrikan_semua_tanpa_dobel(self):
        aktifkan_gateway(self.s)
        self.client.post(self.url)
        self.client.post(self.url)
        self.assertEqual(LogPesan.objects.filter(kode="pengingat_daftar_ulang").count(), 2)
        self.assertIn("belum melakukan *daftar ulang*", LogPesan.objects.first().isi)


class PengingatOtomatisTest(TestCase):
    def setUp(self):
        self.s = aktifkan_gateway(buat_sekolah(no_wa_humas="081299990000"))
        self.p = buat_periode(self.s)
        self.pj = buat_user("pj", Peran.ANGGOTA, self.s, first_name="Siti")
        self.pj.profil.no_wa = "081255556666"
        self.pj.profil.save()

    def test_pengingat_tugas_dan_followup(self):
        hari_ini = timezone.localdate()
        Tugas.objects.create(periode=self.p, judul="Sebar brosur", bulan=hari_ini.replace(day=1),
                             tgl_tenggat=hari_ini - datetime.timedelta(days=2), penanggung_jawab=self.pj)
        Tugas.objects.create(periode=self.p, judul="Masih lama", bulan=hari_ini.replace(day=1),
                             tgl_tenggat=hari_ini + datetime.timedelta(days=20), penanggung_jawab=self.pj)
        buat_calon(self.p, "Ditangani Siti", "081200000001", status="tertarik", petugas_followup=self.pj,
                   tgl_followup_berikutnya=hari_ini)
        lama = buat_calon(self.p, "Tanpa Petugas", "081200000002")
        Calon.objects.filter(pk=lama.pk).update(created_at=timezone.now() - datetime.timedelta(days=5))

        hasil = buat_pengingat_semua()
        self.assertEqual(hasil[self.s.nama], (1, 2))
        tugas = LogPesan.objects.get(kode="pengingat_tugas")
        self.assertEqual(tugas.tujuan, "6281255556666")
        self.assertIn("Sebar brosur", tugas.isi)
        self.assertIn("sudah lewat tenggat 2 hari", tugas.isi)
        ringkas = {l.tujuan: l.isi for l in LogPesan.objects.filter(kode="pengingat_followup")}
        self.assertIn("Ditangani Siti", ringkas["6281255556666"])
        self.assertIn("Tanpa Petugas", ringkas["6281299990000"])  # belum ada petugas → WA Humas
        # dijalankan lagi di hari yang sama: tidak dobel
        self.assertEqual(buat_pengingat_semua()[self.s.nama], (0, 0))

    def test_mode_link_tidak_diproses(self):
        self.s.wa_mode = "link"
        self.s.save()
        self.assertEqual(buat_pengingat_semua(), {})


class PengaturanWATest(TestCase):
    def setUp(self):
        self.s = buat_sekolah()
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.client.login(username="humas", password=PASSWORD)
        self.url = reverse("notifikasi:pengaturan")
        self.data = {"wa_mode": "gateway", "wa_gateway": "fonnte", "wa_gateway_url": "", "wa_jeda_detik": 20,
                     "wa_batas_harian": 100}

    def test_simpan_dan_token_rahasia(self):
        r = self.client.post(self.url, self.data)
        self.assertContains(r, "membutuhkan token")
        self.client.post(self.url, {**self.data, "wa_token": "RAHASIA-123"})
        self.s.refresh_from_db()
        self.assertEqual((self.s.wa_mode, self.s.wa_token), ("gateway", "RAHASIA-123"))
        r = self.client.get(self.url)
        self.assertNotContains(r, "RAHASIA-123")
        self.assertContains(r, "Token tersimpan")
        self.client.post(self.url, {**self.data, "wa_token": ""})  # kosong = tetap
        self.s.refresh_from_db()
        self.assertEqual(self.s.wa_token, "RAHASIA-123")
        self.assertContains(self.client.post(self.url, {**self.data, "wa_jeda_detik": 2}), "minimal 5 detik")

    @mock.patch("apps.notifikasi.gateway.kirim_http", return_value=SUKSES)
    def test_pesan_uji(self, http):
        aktifkan_gateway(self.s)
        r = self.client.post(self.url, {"uji": "1", "no_uji": "0812 9999 0000"}, follow=True)
        self.assertContains(r, "Pesan uji terkirim")
        self.assertEqual(http.call_args.args[1]["target"], "6281299990000")
