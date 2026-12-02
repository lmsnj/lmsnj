"""Tahap 10: insentif perekrut (nominal dinamis, bonus, bukti atribusi, verifikasi, pencairan)."""
import datetime

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.akun.models import Peran
from apps.calon.models import Calon, StatusCalon, ubah_status_calon
from apps.core.testing import PASSWORD, buat_user
from apps.pendaftaran.layanan import kirim_pendaftaran, ubah_status_pendaftaran
from apps.pendaftaran.models import BerkasPendaftaran, StatusPendaftaran
from apps.pendaftaran.tests import buat_pendaftaran, siapkan_sekolah
from apps.referensi.models import Perekrut

from . import layanan
from .models import (
    AturanInsentif, BonusCapaian, JejakReferensi, KlaimInsentif, PencairanInsentif, SkemaInsentif, StatusKlaim,
)

PDF = b"%PDF-1.4 bukti"


def calon_dari_link(periode, perekrut, nama="Ani Rahma", wa="081211110001", jurusan=None):
    """Simulasi calon mengisi form minat lewat link perekrut (jejak digital)."""
    c = Calon(periode=periode, nama=nama, jenis_kelamin="P", no_wa_wali=wa, perekrut=perekrut,
              sumber=perekrut.sumber, jurusan_minat_1=jurusan, persetujuan_data=True)
    c._jejak_tertunda = {"perekrut": perekrut, "kanal": "link_minat", "keterangan": "uji"}
    c.save()
    return c


def daftar_ulang(calon):
    ubah_status_calon(calon, StatusCalon.DAFTAR_ULANG)
    return KlaimInsentif.objects.get(calon=calon)


def mundurkan_pemicu(klaim, hari=30):
    KlaimInsentif.objects.filter(pk=klaim.pk).update(tgl_pemicu=timezone.localdate() - datetime.timedelta(days=hari))
    klaim.refresh_from_db()
    return klaim


class DasarInsentif(TestCase):
    def setUp(self):
        self.s, self.p, self.rpl, self.tkj = siapkan_sekolah("alfa")
        self.skema = SkemaInsentif.objects.create(periode=self.p, nominal_dasar=100000, masa_tunggu_hari=14)
        self.prk = Perekrut.objects.create(periode=self.p, nama="Alumni Ahmad", kategori="alumni", no_wa="6281299990001")
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)


class PerhitunganTest(DasarInsentif):
    def test_klaim_otomatis_mengikuti_status(self):
        c = calon_dari_link(self.p, self.prk)
        k = KlaimInsentif.objects.get(calon=c)
        self.assertEqual((k.status, k.perekrut, k.nominal), (StatusKlaim.MENUNGGU_SYARAT, self.prk, 100000))
        self.assertIn("perkiraan", k.rincian)
        ubah_status_calon(c, StatusCalon.MENDAFTAR)
        k.refresh_from_db()
        self.assertEqual(k.status, StatusKlaim.MENUNGGU_SYARAT)  # pemicu default: daftar ulang
        k = daftar_ulang(c)
        self.assertEqual((k.status, k.tgl_pemicu), (StatusKlaim.SIAP, timezone.localdate()))
        ubah_status_calon(c, StatusCalon.TIDAK_TERTARIK)
        k.refresh_from_db()
        self.assertEqual((k.status, k.nominal), (StatusKlaim.BATAL, 0))

    def test_pemicu_diterima_lewat_pendaftaran(self):
        self.skema.pemicu = "diterima"
        self.skema.save()
        p = buat_pendaftaran(self.p)
        p.kode_ref = self.prk.kode_ref
        p.save()
        kirim_pendaftaran(p)
        k = KlaimInsentif.objects.get(calon=p.calon)
        self.assertEqual(JejakReferensi.objects.get(calon=p.calon).kanal, "link_daftar")
        self.assertEqual(k.status, StatusKlaim.MENUNGGU_SYARAT)
        BerkasPendaftaran.objects.filter(pendaftaran=p).update(status_verifikasi="valid")
        ubah_status_pendaftaran(p, StatusPendaftaran.TERVERIFIKASI)
        ubah_status_pendaftaran(p, StatusPendaftaran.DITERIMA)
        k.refresh_from_db()
        self.assertEqual(k.status, StatusKlaim.SIAP)
        ubah_status_pendaftaran(p, StatusPendaftaran.MUNDUR)
        k.refresh_from_db()
        self.assertEqual(k.status, StatusKlaim.BATAL)

    def test_aturan_paling_spesifik_dan_bonus(self):
        AturanInsentif.objects.create(skema=self.skema, jurusan=self.tkj, nominal=150000)
        AturanInsentif.objects.create(skema=self.skema, jurusan=self.tkj, kategori="alumni", nominal=175000)
        AturanInsentif.objects.create(skema=self.skema, kategori="guru_bk_mitra", nominal=50000)
        BonusCapaian.objects.create(skema=self.skema, jumlah_minimal=3, jenis="per_siswa", nominal=25000)
        BonusCapaian.objects.create(skema=self.skema, jumlah_minimal=2, jenis="sekali", nominal=200000)
        klaim = []
        for i in range(4):
            c = calon_dari_link(self.p, self.prk, f"Siswa {i}", f"08121111000{i}", self.tkj if i == 0 else self.rpl)
            klaim.append(daftar_ulang(c))
            KlaimInsentif.objects.filter(pk=klaim[-1].pk).update(tgl_pemicu=datetime.date(2027, 3, 1 + i))
        layanan.hitung_ulang_perekrut(self.prk)
        nominal = [KlaimInsentif.objects.get(pk=k.pk) for k in klaim]
        self.assertEqual([k.nominal_dasar for k in nominal], [175000, 100000, 100000, 100000])
        self.assertEqual([k.nominal_bonus for k in nominal], [0, 200000, 25000, 25000])
        self.assertIn("aturan TKJ · Alumni", nominal[0].rincian)
        self.assertIn("bonus siswa ke-2", nominal[1].rincian)

    def test_disetujui_dikunci_saat_skema_berubah(self):
        k = mundurkan_pemicu(daftar_ulang(calon_dari_link(self.p, self.prk)))
        layanan.setujui_klaim(k, self.humas, "telepon ke wali")
        c2 = calon_dari_link(self.p, self.prk, "Budi", "081211110002")
        self.skema.nominal_dasar = 300000
        self.skema.save()
        self.assertEqual(KlaimInsentif.objects.get(pk=k.pk).nominal, 100000)  # sudah disetujui: tetap
        self.assertEqual(KlaimInsentif.objects.get(calon=c2).nominal, 300000)

    def test_kategori_dikecualikan_dan_skema_nonaktif(self):
        guru = Perekrut.objects.create(periode=self.p, nama="Pak Guru", kategori="guru")
        self.skema.kategori_dikecualikan = ["guru"]
        self.skema.save()
        k = mundurkan_pemicu(daftar_ulang(calon_dari_link(self.p, guru)))
        self.assertEqual(k.nominal, 0)
        self.assertEqual(layanan.masalah_persetujuan(k, "x"), [])  # tetap bisa diverifikasi (untuk kewajiban), Rp0
        self.skema.is_aktif = False
        self.skema.save()
        self.assertIn("belum diatur", KlaimInsentif.objects.get(pk=k.pk).rincian)


class BuktiTest(DasarInsentif):
    def test_indikator_kuat_lemah_dan_konflik(self):
        c = calon_dari_link(self.p, self.prk)
        k = KlaimInsentif.objects.get(calon=c)
        ind = layanan.indikator_bukti(k)
        self.assertIn("Jejak link/QR perekrut", [i.judul for i in ind])
        self.assertEqual(layanan.kekuatan_bukti(ind)[0], "kuat")
        # perekrut lain juga mengklaim lewat link-nya → peringatan konflik
        lain = Perekrut.objects.create(periode=self.p, nama="Wali Lain", kategori="wali_santri")
        layanan.catat_jejak(c, lain, "link_minat")
        ind = layanan.indikator_bukti(k)
        self.assertIn("Diklaim lebih dari satu perekrut", [i.judul for i in ind])
        self.assertEqual(layanan.kekuatan_bukti(ind)[0], "sedang")

    def test_manual_terlambat_dan_nomor_keluarga(self):
        c = Calon.objects.create(periode=self.p, nama="Cici", jenis_kelamin="P", no_wa_wali="081299990001",
                                 persetujuan_data=True)
        Calon.objects.filter(pk=c.pk).update(created_at=timezone.now() - datetime.timedelta(days=10))
        c.refresh_from_db()
        c.perekrut = self.prk
        c.save()
        k = KlaimInsentif.objects.get(calon=c)
        judul = [i.judul for i in layanan.indikator_bukti(k)]
        for j in ("Tanpa jejak link/QR", "Sudah terdata sebelum perekrut", "No. WA perekrut = keluarga siswa"):
            self.assertIn(j, judul)
        self.assertEqual(layanan.kekuatan_bukti(layanan.indikator_bukti(k))[0], "lemah")

    def test_konfirmasi_orang_tua_publik(self):
        k = daftar_ulang(calon_dari_link(self.p, self.prk))
        url = reverse("publik:konfirmasi_perekrut", args=[self.s.slug, k.token_konfirmasi])
        r = self.client.get(url)
        self.assertContains(r, "Alumni Ahmad")
        self.assertContains(r, "Ani")
        self.assertNotContains(r, "Rahma")  # hanya nama depan
        self.client.post(url, {"jawaban": "tidak", "catatan": "Diajak tetangga"})
        k.refresh_from_db()
        self.assertEqual((k.konfirmasi, k.konfirmasi_catatan), ("tidak", "Diajak tetangga"))
        self.client.post(url, {"jawaban": "ya"})  # tidak bisa diubah lewat link
        k.refresh_from_db()
        self.assertEqual(k.konfirmasi, "tidak")
        self.assertIn("Orang tua membantah. Klaim tidak bisa disetujui.", layanan.masalah_persetujuan(k, "x"))
        self.assertEqual(self.client.get(reverse("publik:konfirmasi_perekrut", args=[self.s.slug, "palsu"])).status_code, 404)

    def test_konfirmasi_lolos_csrf(self):
        """Regresi: Referrer-Policy no-referrer membuat browser mengirim Origin: null -> 403 CSRF."""
        from django.test import Client

        k = daftar_ulang(calon_dari_link(self.p, self.prk))
        url = reverse("publik:konfirmasi_perekrut", args=[self.s.slug, k.token_konfirmasi])
        c = Client(enforce_csrf_checks=True)
        r = c.get(url)
        self.assertEqual(r["Referrer-Policy"], "same-origin")
        self.assertNotContains(r, "no-referrer")
        token = r.context["csrf_token"]
        r = c.post(url, {"jawaban": "ya", "csrfmiddlewaretoken": str(token)}, HTTP_ORIGIN="http://testserver")
        self.assertEqual(r.status_code, 200)
        k.refresh_from_db()
        self.assertEqual(k.konfirmasi, "ya")


class VerifikasiPanelTest(DasarInsentif):
    def setUp(self):
        super().setUp()
        self.client.login(username="humas", password=PASSWORD)
        self.calon = calon_dari_link(self.p, self.prk)
        self.klaim = daftar_ulang(self.calon)

    def aksi(self, **data):
        return self.client.post(reverse("insentif:aksi", args=[self.klaim.pk]), data, follow=True)

    def test_alur_setujui_dan_cairkan(self):
        self.assertContains(self.client.get(reverse("insentif:daftar")), "Ani Rahma")
        r = self.client.get(reverse("insentif:detail", args=[self.klaim.pk]))
        self.assertContains(r, "Masa tunggu belum lewat")
        self.assertContains(self.aksi(aksi="setujui", catatan="ok"), "Masa tunggu belum lewat")
        mundurkan_pemicu(self.klaim)
        r = self.aksi(aksi="setujui")
        self.assertContains(r, "Orang tua belum mengonfirmasi")
        r = self.aksi(aksi="konfirmasi_manual", jawaban="ya", catatan="ditelepon")
        self.klaim.refresh_from_db()
        self.assertEqual(self.klaim.konfirmasi, "ya")
        self.aksi(aksi="setujui")
        self.klaim.refresh_from_db()
        self.assertEqual((self.klaim.status, self.klaim.diverifikasi_oleh), (StatusKlaim.DISETUJUI, self.humas))
        # perekrut dengan insentif disetujui tidak bisa dihapus
        self.client.post(reverse("referensi:hapus", args=[self.prk.pk]))
        self.assertTrue(Perekrut.objects.filter(pk=self.prk.pk).exists())
        # pencairan
        self.assertContains(self.client.get(reverse("insentif:rekap")), "Cairkan")
        bukti = SimpleUploadedFile("tf.pdf", PDF, content_type="application/pdf")
        r = self.client.post(reverse("insentif:cairkan", args=[self.prk.pk]),
                             {"klaim": [self.klaim.pk], "metode": "transfer", "tanggal": "2027-04-01",
                              "keterangan": "BRI 123", "bukti": bukti}, follow=True)
        self.assertContains(r, "Rp100.000")
        pc = PencairanInsentif.objects.get()
        self.klaim.refresh_from_db()
        self.assertEqual((self.klaim.status, self.klaim.pencairan, pc.total), (StatusKlaim.DIBAYAR, pc, 100000))
        self.assertEqual(self.client.get(reverse("insentif:pencairan_file", args=[pc.pk])).status_code, 200)
        r = self.client.get(reverse("insentif:ekspor"))
        self.assertEqual(r.status_code, 200)

    def test_tolak_wajib_alasan_dan_buka_kembali(self):
        self.assertContains(self.aksi(aksi="tolak"), "alasan penolakan")
        self.aksi(aksi="tolak", catatan="Bukan ajakan beliau")
        self.klaim.refresh_from_db()
        self.assertEqual(self.klaim.status, StatusKlaim.DITOLAK)
        self.aksi(aksi="buka")
        self.klaim.refresh_from_db()
        self.assertEqual(self.klaim.status, StatusKlaim.SIAP)

    def test_pengaturan_nominal(self):
        r = self.client.post(reverse("insentif:pengaturan"), {"bagian": "aturan", "jurusan": self.rpl.pk,
                                                             "nominal": 125000}, follow=True)
        self.assertContains(r, "Rp125.000")
        self.client.post(reverse("insentif:pengaturan"), {"bagian": "bonus", "jumlah_minimal": 1,
                                                         "jenis": "per_siswa", "nominal": 10000})
        self.klaim.refresh_from_db()
        self.assertEqual(self.klaim.nominal, 100000 + 10000)  # calon tanpa jurusan → nominal dasar
        self.client.post(reverse("insentif:pengaturan"), {
            "is_aktif": "on", "pemicu": "mendaftar", "nominal_dasar": 80000, "masa_tunggu_hari": 0,
            "wajib_konfirmasi_wali": "", "kategori_dikecualikan": ["guru"], "keterangan_publik": "Cair tiap akhir bulan",
            "kebijakan_pj": "tanpa_perekrut", "kewajiban_target": 5, "kewajiban_denda_per_siswa": 200000,
            "kewajiban_denda_nol": 1000000})
        self.skema.refresh_from_db()
        self.assertEqual((self.skema.nominal_dasar, self.skema.kategori_dikecualikan), (80000, ["guru"]))
        self.klaim.refresh_from_db()
        self.assertEqual(self.klaim.nominal, 90000)

    def test_bukti_panel_dan_isolasi(self):
        r = self.client.post(reverse("insentif:unggah_bukti", args=[self.klaim.pk]),
                             {"file": SimpleUploadedFile("chat.pdf", PDF), "keterangan": "chat wali"}, follow=True)
        self.assertContains(r, "chat wali")
        b = self.klaim.bukti.get()
        self.assertEqual(self.client.get(reverse("insentif:bukti_file", args=[b.pk])).status_code, 200)
        r = self.client.post(reverse("insentif:unggah_bukti", args=[self.klaim.pk]),
                             {"file": SimpleUploadedFile("x.pdf", b"bukan pdf")})
        self.assertContains(r, "tidak sesuai")
        # sekolah lain tidak bisa melihat klaim/bukti
        s2, *_ = siapkan_sekolah("beta")
        buat_user("humas_b", Peran.ADMIN_SEKOLAH, s2)
        self.client.login(username="humas_b", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("insentif:detail", args=[self.klaim.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("insentif:bukti_file", args=[b.pk])).status_code, 404)

    def test_hak_akses_peran(self):
        buat_user("kepsek", Peran.KEPALA_SEKOLAH, self.s)
        buat_user("panitia", Peran.ANGGOTA, self.s)
        self.client.login(username="kepsek", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("insentif:detail", args=[self.klaim.pk])).status_code, 200)
        self.assertEqual(self.aksi(aksi="tolak", catatan="x").status_code, 403)
        self.assertEqual(self.client.get(reverse("insentif:pengaturan")).status_code, 403)
        self.client.login(username="panitia", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("insentif:daftar")).status_code, 403)

    def test_wa_konfirmasi_tercatat(self):
        from apps.notifikasi.registry import ambil

        j = ambil("insentif_konfirmasi")
        nomor, isi, kode = j.susun(self.klaim, None)
        self.assertEqual(nomor, self.calon.no_wa_wali)
        self.assertIn(self.klaim.token_konfirmasi, isi)
        self.assertIn("Alumni Ahmad", isi)


class DashboardPerekrutTest(DasarInsentif):
    def test_insentif_dan_unggah_bukti(self):
        k = daftar_ulang(calon_dari_link(self.p, self.prk))
        r = self.client.get(self.prk.path_dashboard)
        self.assertContains(r, "Insentif Anda")
        self.assertContains(r, "Rp100.000")
        url = reverse("publik:perekrut_bukti", args=[self.s.slug, self.prk.token_dashboard, k.pk])
        r = self.client.post(url, {"file": SimpleUploadedFile("foto.pdf", PDF), "keterangan": "kunjungan"}, follow=True)
        self.assertContains(r, "terkirim")
        self.assertTrue(k.bukti.get().dari_perekrut)
        lain = Perekrut.objects.create(periode=self.p, nama="Orang lain")
        url_lain = reverse("publik:perekrut_bukti", args=[self.s.slug, lain.token_dashboard, k.pk])
        self.assertEqual(self.client.post(url_lain, {"file": SimpleUploadedFile("f.pdf", PDF)}).status_code, 404)
        # setelah disetujui, perekrut tidak bisa menambah bukti
        layanan.setujui_klaim(mundurkan_pemicu(KlaimInsentif.objects.get(pk=k.pk)), self.humas, "ok")
        r = self.client.post(url, {"file": SimpleUploadedFile("f2.pdf", PDF)}, follow=True)
        self.assertContains(r, "sudah diputuskan")
        self.assertEqual(k.bukti.count(), 1)

    def test_tanpa_skema_aktif_bagian_insentif_tidak_tampil(self):
        self.skema.is_aktif = False
        self.skema.save()
        self.assertNotContains(self.client.get(self.prk.path_dashboard), "Insentif Anda")

    def test_minat_lewat_link_publik_mencatat_jejak(self):
        r = self.client.post(reverse("publik:minat", args=[self.s.slug]), {
            "nama": "Dewi Lestari", "jenis_kelamin": "P", "asal_sekolah": "MTs A", "kelas": "IX",
            "nama_wali": "Ibu Dewi", "no_wa_wali": "081277770001", "persetujuan_data": "on", "ref": self.prk.kode_ref,
            "jurusan_minat_1": self.rpl.pk, "alamat_desa": "Karanganyar", "kecamatan": "Paiton"})
        self.assertEqual(r.status_code, 302)
        c = Calon.objects.get(nama="Dewi Lestari")
        self.assertEqual(c.perekrut, self.prk)
        self.assertEqual(list(JejakReferensi.objects.filter(calon=c).values_list("kanal", flat=True)), ["link_minat"])
        self.assertIn("Jejak link/QR perekrut", [i.judul for i in layanan.indikator_bukti(c.klaim_insentif.get())])
