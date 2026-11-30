import datetime
import io

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from apps.akun.models import Peran
from apps.calon.models import Calon, RiwayatFollowUp, StatusCalon, ubah_status_calon
from apps.core.testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user
from apps.pendaftaran.tests import buat_pendaftaran
from apps.promosi.models import SekolahAsal
from apps.promosi.tests import buat_calon, buat_sumber
from apps.referensi.tests import buat_perekrut
from apps.rencana.generator import buat_rencana, susun_pratinjau
from apps.rencana.models import Tugas
from apps.sekolah.models import KuotaJurusan

from .statistik import hitung, warna_indikator

D = datetime.date
TZ = timezone.get_current_timezone()


def pada(tgl):
    return datetime.datetime.combine(tgl, datetime.time(10, 0), tzinfo=TZ)


class IndikatorTest(SimpleTestCase):
    def test_ambang_warna(self):
        self.assertEqual([warna_indikator(p) for p in (120, 100, 99.9, 75, 74.9, 0, None)],
                         ["hijau", "hijau", "kuning", "kuning", "merah", "merah", None])


class StatistikTest(TestCase):
    """Skenario kecil yang angkanya dihitung manual."""

    def setUp(self):
        self.s = buat_sekolah()
        self.p = buat_periode(self.s, target_total=200)
        self.rpl = buat_jurusan(self.s, "RPL")
        self.tkj = buat_jurusan(self.s, "TKJ", "Teknik Komputer")
        KuotaJurusan.objects.create(periode=self.p, jurusan=self.rpl, kuota=10)
        KuotaJurusan.objects.create(periode=self.p, jurusan=self.tkj, kuota=10)
        buat_rencana(self.p, susun_pratinjau(self.p, 200, None, D(2026, 12, 1), D(2027, 7, 1), None))
        self.brosur = buat_sumber(self.p, nama="Brosur", biaya=400000)
        self.kunjungan = buat_sumber(self.p, nama="Kunjungan MTs A", jenis="kunjungan", biaya=100000)
        self.mts_a = SekolahAsal.objects.create(sekolah=self.s, nama="MTs A")
        # 10 calon: 4 brosur, 5 kunjungan, 1 tanpa sumber
        data = [
            # nama, sumber, status, tgl terdata, kecamatan
            ("C1", self.brosur, "baru", D(2026, 12, 5), "Paku"),
            ("C2", self.brosur, "dihubungi", D(2026, 12, 6), "paku"),
            ("C3", self.brosur, "tertarik", D(2027, 1, 3), "Paku"),
            ("C4", self.brosur, "tidak_tertarik", D(2027, 1, 4), "Gading"),
            ("C5", self.kunjungan, "tertarik", D(2027, 1, 5), "Gading"),
            ("C6", self.kunjungan, "mendaftar", D(2027, 1, 6), "Gading"),
            ("C7", self.kunjungan, "mendaftar", D(2027, 1, 7), ""),
            ("C8", self.kunjungan, "daftar_ulang", D(2027, 1, 8), "Gading"),
            ("C9", self.kunjungan, "daftar_ulang", D(2027, 2, 1), "Gading"),
            ("C10", None, "baru", D(2027, 2, 2), "Lain"),
        ]
        for i, (nama, sumber, status, tgl, kec) in enumerate(data):
            c = buat_calon(self.p, nama, f"0812000000{i:02d}", sumber=sumber, kecamatan=kec,
                           sekolah_asal=self.mts_a if i < 6 else None, sekolah_asal_lain="" if i < 6 else "SMP B",
                           jurusan_minat_1=self.rpl if i % 2 == 0 else self.tkj)
            Calon.objects.filter(pk=c.pk).update(created_at=pada(tgl), status=status)
        # C6 menjadi pendaftar pada Februari (tercatat di riwayat)
        c6 = Calon.objects.get(nama="C6")
        RiwayatFollowUp.objects.create(calon=c6, tanggal=pada(D(2027, 2, 10)), status_lama="tertarik",
                                       status_baru="mendaftar", metode="ubah_status")
        self.st = hitung(self.p, hari_ini=D(2027, 2, 15))

    def test_kartu_dan_funnel(self):
        k = self.st.kartu
        self.assertEqual((k["calon"], k["pendaftar"], k["daftar_ulang"], k["persen_tercapai"]), (10, 4, 2, 1.0))
        self.assertEqual([(f["jumlah"], f["konversi"]) for f in self.st.funnel],
                         [(10, None), (6, 60.0), (4, 66.7), (2, 50.0)])

    def test_progres_bulanan_dan_indikator(self):
        b = {x["bulan"]: x for x in self.st.bulanan}
        self.assertEqual((b[D(2026, 12, 1)]["aktual_calon"], b[D(2027, 1, 1)]["aktual_calon"]), (2, 8))
        self.assertEqual(b[D(2027, 2, 1)]["aktual_calon"], 10)
        # pendaftar Januari: C7, C8 (tanpa riwayat → tgl terdata); C6 baru di Februari; C9 di Februari
        self.assertEqual((b[D(2027, 1, 1)]["aktual_pendaftar"], b[D(2027, 2, 1)]["aktual_pendaftar"]), (2, 4))
        self.assertIsNone(b[D(2027, 3, 1)]["aktual_calon"])  # bulan depan belum ada data
        ind = self.st.indikator
        self.assertEqual((ind["bulan"], ind["aktual_calon"], ind["target_calon"]), (D(2027, 2, 1), 10, 225))
        self.assertEqual(ind["warna_calon"], "merah")

    def test_per_sumber(self):
        j = {d["label"]: d for d in self.st.per_jenis_sumber}
        self.assertEqual((j["Brosur"]["calon"], j["Brosur"]["pendaftar"], j["Brosur"]["biaya_per_calon"]), (4, 0, 100000))
        self.assertIsNone(j["Brosur"]["biaya_per_pendaftar"])
        kj = j["Kunjungan ke MTs/SMP"]
        self.assertEqual((kj["calon"], kj["pendaftar"], kj["konversi"], kj["biaya_per_calon"], kj["biaya_per_pendaftar"]),
                         (5, 4, 80.0, 20000, 25000))
        self.assertEqual((kj["target"], kj["persen_target"]), (300, 1.7))
        self.assertEqual(j["Tanpa sumber"]["calon"], 1)

    def test_sekolah_asal_jurusan_wilayah(self):
        sa = self.st.per_sekolah_asal
        self.assertEqual((sa[0]["nama"], sa[0]["calon"], sa[0]["porsi"]), ("MTs A", 6, 60.0))
        self.assertEqual((sa[1]["nama"], sa[1]["calon"]), ("SMP B", 4))
        jur = {k["jurusan"].kode: k for k in self.st.per_jurusan}
        self.assertEqual((jur["RPL"]["peminat"], jur["TKJ"]["peminat"]), (5, 5))
        w = {d["kecamatan"].lower(): d for d in self.st.per_wilayah}
        self.assertEqual(w["paku"]["calon"], 3)  # "Paku" & "paku" digabung
        self.assertEqual((w["gading"]["calon"], w["gading"]["pendaftar"]), (5, 3))
        self.assertIn("(tidak diisi)", w)

    def test_rekomendasi(self):
        teks = " | ".join(t for _, t in self.st.rekomendasi)
        self.assertIn("Progres calon bulan ini merah", teks)
        self.assertIn("MTs A menyumbang 60% calon", teks)
        self.assertIn("Ada 2 calon belum dihubungi lebih dari 3 hari", teks)  # C1 & C10 berstatus baru
        self.assertIn("2 jurusan baru terisi < 50% kuota: RPL (0%), TKJ (0%)", teks)
        self.assertEqual(sum("kuota" in t for _, t in self.st.rekomendasi), 1)
        self.assertNotIn("biayanya tinggi", teks)  # sumber < 5 calon tidak dinilai

    def test_aturan_sumber_mahal_konversi_rendah(self):
        for i in range(3):  # brosur kini 7 calon, 0 pendaftar → biaya/calon tinggi, konversi 0%
            buat_calon(self.p, f"Tambahan {i}", f"08139999000{i}", sumber=self.brosur)
        teks = " | ".join(t for _, t in hitung(self.p, hari_ini=D(2027, 2, 15)).rekomendasi)
        self.assertIn("“Brosur” biayanya tinggi tetapi konversinya rendah (0%)", teks)
        self.assertNotIn("Kunjungan MTs A” biayanya", teks)

    def test_kinerja_tim(self):
        petugas = buat_user("panitia", Peran.ANGGOTA, self.s, first_name="Bu Panitia")
        c = Calon.objects.get(nama="C1")
        ubah_status_calon(c, "dihubungi", petugas=petugas, metode="wa")
        Tugas.objects.create(periode=self.p, judul="Lewat", bulan=D(2027, 1, 1), tgl_tenggat=D(2027, 1, 31),
                             penanggung_jawab=petugas)
        Tugas.objects.create(periode=self.p, judul="Beres", bulan=D(2027, 1, 1), penanggung_jawab=petugas,
                             status="selesai")
        st = hitung(self.p, hari_ini=D(2027, 2, 15))
        baris = next(t for t in st.tim if t["user"] == petugas)
        self.assertEqual((baris["tugas"], baris["selesai"], baris["terlambat"], baris["followup"], baris["calon"]),
                         (2, 1, 1, 1, 1))
        self.assertIn("1 tugas rencana kerja terlambat", " ".join(t for _, t in st.rekomendasi))

    def test_aktivitas_bulan_laporan(self):
        st = hitung(self.p, hari_ini=D(2027, 2, 15), bulan_laporan=D(2027, 1, 1))
        a = st.aktivitas_bulan
        self.assertEqual((a["calon_baru"], a["pendaftar_baru"]), (6, 2))

    def test_hijau_bila_sesuai_target(self):
        st = hitung(self.p, hari_ini=D(2026, 12, 20))
        self.assertEqual((st.indikator["aktual_calon"], st.indikator["target_calon"]), (2, 50))
        tb = self.p.target_bulanan.get(bulan=D(2026, 12, 1))
        tb.target_calon_kumulatif = 2
        tb.save()
        self.assertEqual(hitung(self.p, hari_ini=D(2026, 12, 20)).indikator["warna_calon"], "hijau")


class DashboardViewTest(TestCase):
    def setUp(self):
        self.s = buat_sekolah()
        self.p = buat_periode(self.s)
        buat_rencana(self.p, susun_pratinjau(self.p, 200, None, D(2026, 12, 1), D(2027, 7, 1), None))
        buat_calon(self.p, "Calon Alfa", sumber=buat_sumber(self.p))
        lain = buat_periode(buat_sekolah("beta"))
        for i in range(5):
            buat_calon(lain, f"Beta {i}", f"08130000000{i}")

    def masuk(self, peran):
        buat_user(f"u_{peran}", peran, self.s)
        self.client.login(username=f"u_{peran}", password=PASSWORD)

    def test_dashboard_hanya_data_sekolah_sendiri(self):
        self.masuk(Peran.ADMIN_SEKOLAH)
        r = self.client.get(reverse("core:beranda"))
        self.assertEqual(r.context["st"].kartu["calon"], 1)
        self.assertContains(r, 'id="data-grafik"')
        self.assertContains(r, "chart.js@4.4.6")
        self.assertContains(r, "Progres vs target bulanan")

    def test_laporan_hak_akses(self):
        self.masuk(Peran.ANGGOTA)
        self.assertEqual(self.client.get(reverse("core:beranda")).status_code, 200)
        for nama in ("laporan", "cetak", "excel"):
            self.assertEqual(self.client.get(reverse(f"dashboard:{nama}")).status_code, 403)
        self.client.logout()
        self.masuk(Peran.KEPALA_SEKOLAH)
        for nama in ("laporan", "cetak", "excel"):
            self.assertEqual(self.client.get(reverse(f"dashboard:{nama}")).status_code, 200)

    def test_excel_laporan(self):
        self.masuk(Peran.ADMIN_SEKOLAH)
        r = self.client.get(reverse("dashboard:excel"))
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["Ringkasan", "Bulanan", "Per jenis sumber", "Per sumber",
                                         "Sekolah asal (top 10)", "Per jurusan", "Per kecamatan", "Perekrut",
                                         "Kinerja tim", "Rekomendasi"])
        self.assertEqual(wb["Ringkasan"]["B6"].value, 1)  # calon terdata
        self.assertEqual(wb["Bulanan"].max_row, 9)  # header + 8 bulan

    def test_cetak_laporan_bulanan(self):
        self.masuk(Peran.ADMIN_SEKOLAH)
        r = self.client.get(reverse("dashboard:cetak") + "?bulan=2027-01")
        self.assertContains(r, "Bulan Januari 2027")
        self.assertContains(r, "Aktivitas bulan Januari 2027")
        self.assertContains(r, "Rekomendasi tindak lanjut")
        self.assertEqual(self.client.get(reverse("dashboard:cetak") + "?bulan=ngawur").status_code, 200)

    def test_tanpa_periode_atau_tanpa_target(self):
        self.masuk(Peran.ADMIN_SEKOLAH)
        self.p.target_bulanan.all().delete()
        self.assertContains(self.client.get(reverse("core:beranda")), "Target bulanan belum dibuat")
        self.p.is_aktif = False
        self.p.save()
        self.assertContains(self.client.get(reverse("core:beranda")), "Belum ada periode rekrutmen aktif")


class ExportPendaftarTest(TestCase):
    def test_export_pendaftar(self):
        s = buat_sekolah()
        p = buat_periode(s)
        buat_jurusan(s)
        buat_pendaftaran(p, "Pendaftar Satu", status="menunggu_verifikasi", no_pendaftaran="SPMB-2027-0001", berkas=False)
        buat_pendaftaran(p, "Masih Draft", berkas=False)
        beta = buat_sekolah("beta")
        buat_jurusan(beta)
        buat_pendaftaran(buat_periode(beta), "Orang Beta", status="menunggu_verifikasi",
                         no_pendaftaran="SPMB-2027-0001", berkas=False)
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.get(reverse("pendaftaran:export"))
        baris = list(load_workbook(io.BytesIO(r.content))["Pendaftar"].iter_rows(min_row=2, values_only=True))
        self.assertEqual([(b[0], b[4]) for b in baris], [("SPMB-2027-0001", "Pendaftar Satu")])
        self.client.logout()
        buat_user("panitia", Peran.ANGGOTA, s)
        self.client.login(username="panitia", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("pendaftaran:export")).status_code, 403)
