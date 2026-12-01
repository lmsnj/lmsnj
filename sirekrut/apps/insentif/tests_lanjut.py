"""PJ sekolah asal, persetujuan bertahap (dinamis), dan kewajiban rekrut guru sertifikasi."""
from django.test import TestCase
from django.urls import reverse

from apps.akun.models import Peran
from apps.calon.models import Calon
from apps.core.testing import PASSWORD, buat_user
from apps.pendaftaran.tests import siapkan_sekolah
from apps.promosi.models import SekolahAsal
from apps.referensi.models import Perekrut

from . import kewajiban, layanan
from .models import KlaimInsentif, SkemaInsentif, StatusKlaim, TahapPersetujuan
from .tests import calon_dari_link, daftar_ulang, mundurkan_pemicu


class DasarTest(TestCase):
    def setUp(self):
        self.s, self.p, self.rpl, self.tkj = siapkan_sekolah("alfa")
        self.skema = SkemaInsentif.objects.create(periode=self.p, nominal_dasar=100000, masa_tunggu_hari=0,
                                                  wajib_konfirmasi_wali=False)
        self.mts = SekolahAsal.objects.create(sekolah=self.s, nama="MTs Mitra 1")
        self.humas = buat_user("humas", Peran.ADMIN_SEKOLAH, self.s)
        self.kepsek = buat_user("kepsek", Peran.KEPALA_SEKOLAH, self.s)

    def calon_mts(self, nama="Siswa MTs", wa="081211119999", perekrut=None):
        return Calon.objects.create(periode=self.p, nama=nama, jenis_kelamin="L", no_wa_wali=wa,
                                    sekolah_asal=self.mts, perekrut=perekrut, persetujuan_data=True)


class PJSekolahTest(DasarTest):
    def test_pj_menghitung_siswa_dari_sekolahnya_sampai_daftar_ulang(self):
        c1 = self.calon_mts("Ahmad", "081200000001")
        pj = Perekrut.objects.create(periode=self.p, nama="Bu BK Mitra", kategori="guru_bk_mitra",
                                     sekolah_asal=self.mts)
        c2 = self.calon_mts("Budi", "081200000002")  # setelah PJ ditetapkan
        k1 = KlaimInsentif.objects.get(calon=c1, perekrut=pj)  # siswa lama ikut terhitung
        self.assertEqual((k1.dasar, k1.status), ("pj_sekolah", StatusKlaim.MENUNGGU_SYARAT))
        k2 = daftar_ulang(c2)
        self.assertEqual(k2.status, StatusKlaim.SIAP)  # baru bisa dicairkan setelah daftar ulang
        judul = [i.judul for i in layanan.indikator_bukti(k2)]
        self.assertIn("Asal sekolah cocok", judul)
        # siswa pindah asal sekolah → klaim PJ batal
        c1.sekolah_asal = SekolahAsal.objects.create(sekolah=self.s, nama="SMP Lain")
        c1.save()
        k1.refresh_from_db()
        self.assertEqual(k1.status, StatusKlaim.BATAL)

    def test_kebijakan_pj_bila_ada_perekrut_lain(self):
        pj = Perekrut.objects.create(periode=self.p, nama="Pak BK", sekolah_asal=self.mts)
        alumni = Perekrut.objects.create(periode=self.p, nama="Alumni", kategori="alumni")
        c = self.calon_mts(perekrut=alumni)
        self.assertEqual(set(KlaimInsentif.objects.filter(calon=c).values_list("perekrut__nama", flat=True)), {"Alumni"})
        self.skema.kebijakan_pj = "selalu"
        self.skema.save()
        self.assertEqual(KlaimInsentif.objects.filter(calon=c).exclude(status=StatusKlaim.BATAL).count(), 2)
        self.skema.kebijakan_pj = "nonaktif"
        self.skema.save()
        self.assertEqual(KlaimInsentif.objects.get(calon=c, perekrut=pj).status, StatusKlaim.BATAL)

    def test_satu_pj_per_sekolah_dan_form(self):
        Perekrut.objects.create(periode=self.p, nama="PJ Pertama", sekolah_asal=self.mts)
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.post(reverse("referensi:tambah"), {"nama": "PJ Kedua", "kategori": "guru_bk_mitra",
                                                          "sekolah_asal": self.mts.pk, "is_aktif": "on"})
        self.assertContains(r, "sudah punya PJ")


class PersetujuanBertahapTest(DasarTest):
    def setUp(self):
        super().setUp()
        self.prk = Perekrut.objects.create(periode=self.p, nama="Alumni A", kategori="alumni")
        self.bendahara = buat_user("bendahara", Peran.ANGGOTA, self.s)
        t1 = TahapPersetujuan.objects.create(skema=self.skema, urutan=1, nama="Verifikasi Waka Humas",
                                             peran=Peran.ADMIN_SEKOLAH)
        t2 = TahapPersetujuan.objects.create(skema=self.skema, urutan=2, nama="Persetujuan Kepala Sekolah",
                                             peran=Peran.KEPALA_SEKOLAH, nominal_minimal=150000)
        t3 = TahapPersetujuan.objects.create(skema=self.skema, urutan=3, nama="Bendahara")
        t3.pengguna.add(self.bendahara)
        self.tahap = (t1, t2, t3)

    def test_tahap_berurutan_peran_orang_tertentu_dan_batas_nominal(self):
        k = mundurkan_pemicu(daftar_ulang(calon_dari_link(self.p, self.prk)))
        self.assertEqual([t.nama for t in layanan.tahap_berlaku(k)], ["Verifikasi Waka Humas", "Bendahara"])  # < 150rb
        self.assertFalse(layanan.boleh_memutuskan(self.bendahara, k))  # belum gilirannya
        self.assertFalse(layanan.boleh_memutuskan(self.kepsek, k))
        k = layanan.setujui_klaim(k, self.humas)
        self.assertEqual(k.status, StatusKlaim.SIAP)
        self.assertFalse(layanan.boleh_memutuskan(self.humas, k))  # satu orang satu tahap
        self.assertTrue(layanan.boleh_memutuskan(self.bendahara, k))
        k = layanan.setujui_klaim(k, self.bendahara, "dana tersedia")
        self.assertEqual(k.status, StatusKlaim.DISETUJUI)
        # nominal besar → tahap Kepala Sekolah ikut berlaku
        self.skema.nominal_dasar = 200000
        self.skema.save()
        k2 = mundurkan_pemicu(daftar_ulang(calon_dari_link(self.p, self.prk, "Budi", "081211110002")))
        self.assertEqual(len(layanan.tahap_berlaku(k2)), 3)

    def test_panel_kepsek_memutuskan_tahapnya_dan_tolak_di_tengah(self):
        self.skema.nominal_dasar = 200000
        self.skema.save()
        k = mundurkan_pemicu(daftar_ulang(calon_dari_link(self.p, self.prk)))
        self.client.login(username="kepsek", password=PASSWORD)
        url = reverse("insentif:aksi", args=[k.pk])
        self.assertEqual(self.client.post(url, {"aksi": "setujui"}).status_code, 403)  # tahap 1 bukan haknya
        layanan.setujui_klaim(k, self.humas)
        r = self.client.get(reverse("insentif:daftar"))
        self.assertContains(r, "1 klaim menunggu keputusan Anda")
        self.client.post(url, {"aksi": "setujui", "catatan": "ok"})
        k.refresh_from_db()
        self.assertEqual((k.status, k.persetujuan.filter(aktif=True).count()), (StatusKlaim.SIAP, 2))
        self.client.login(username="bendahara", password=PASSWORD)
        self.client.post(url, {"aksi": "tolak", "catatan": "Rekening tidak valid"})
        k.refresh_from_db()
        self.assertEqual(k.status, StatusKlaim.DITOLAK)
        layanan.buka_kembali_klaim(k, self.humas)
        k.refresh_from_db()
        self.assertEqual((k.status, k.persetujuan.filter(aktif=True).count()), (StatusKlaim.SIAP, 0))

    def test_halaman_pengaturan_tahap(self):
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.post(reverse("insentif:pengaturan"), {"bagian": "tahap", "urutan": 4, "nama": "Kosong"})
        self.assertContains(r, "Pilih peran atau minimal satu orang")
        self.client.post(reverse("insentif:pengaturan"), {"bagian": "tahap", "urutan": 4, "nama": "Kajur",
                                                         "pengguna": [self.bendahara.pk]})
        self.assertTrue(TahapPersetujuan.objects.filter(nama="Kajur").exists())
        self.assertContains(self.client.get(reverse("insentif:pengaturan")), "Persetujuan Kepala Sekolah")


class KewajibanGuruTest(DasarTest):
    def setUp(self):
        super().setUp()
        self.skema.kewajiban_aktif = True
        self.skema.kategori_dikecualikan = ["guru"]
        self.skema.save()
        self.guru = buat_user("guru_rpl", Peran.ANGGOTA, self.s, first_name="Budi")
        self.guru.profil.wajib_rekrut = True
        self.guru.profil.save()
        self.guru_nol = buat_user("guru_tkj", Peran.ANGGOTA, self.s, first_name="Sari")
        self.guru_nol.profil.wajib_rekrut = True
        self.guru_nol.profil.save()
        kewajiban.siapkan_perekrut_guru(self.p)
        self.prk = Perekrut.objects.get(user=self.guru)

    def siswa(self, i, konfirmasi="ya", setujui=True):
        k = mundurkan_pemicu(daftar_ulang(calon_dari_link(self.p, self.prk, f"Siswa {i}", f"0812333300{i:02d}")))
        if konfirmasi:
            KlaimInsentif.objects.filter(pk=k.pk).update(konfirmasi=konfirmasi)
            k.refresh_from_db()
        if setujui:
            layanan.setujui_klaim(k, self.humas)
        return k

    def test_rumus_penggantian(self):
        self.assertEqual([kewajiban.hitung_penggantian(self.skema, n) for n in (0, 1, 3, 4, 5, 9)],
                         [1000000, 800000, 400000, 200000, 0, 0])

    def test_hanya_siswa_tervalidasi_yang_dihitung(self):
        self.assertEqual((self.prk.kategori, self.prk.nama), ("guru", "Budi"))
        self.siswa(1)
        self.siswa(2)
        self.siswa(3, konfirmasi="")          # disetujui tapi orang tua belum membenarkan → tidak sah
        self.siswa(4, setujui=False)          # masih menunggu persetujuan → diproses
        calon_dari_link(self.p, self.prk, "Belum Daftar Ulang", "081233339999")
        rekap = {b.user.username: b for b in kewajiban.rekap_kewajiban(self.p, self.skema)}
        b = rekap["guru_rpl"]
        self.assertEqual((b.n_sah, len(b.proses), len(b.tidak_sah), b.penggantian), (2, 2, 1, 600000))
        self.assertEqual(rekap["guru_tkj"].penggantian, 1000000)
        self.assertEqual(KlaimInsentif.objects.filter(perekrut=self.prk).first().nominal, 0)  # guru: tanpa insentif
        self.skema.kewajiban_butuh_konfirmasi = False
        self.skema.save()
        self.assertEqual(kewajiban.rekap_kewajiban(self.p, self.skema, user=self.guru)[0].n_sah, 3)

    def test_guru_tidak_bisa_memutuskan_klaim_sendiri(self):
        self.guru.profil.peran = Peran.ADMIN_SEKOLAH  # walau guru ini juga admin
        self.guru.profil.save()
        k = self.siswa(1, setujui=False)
        guru = type(self.guru).objects.get(pk=self.guru.pk)
        self.assertFalse(layanan.boleh_memutuskan(guru, k))
        self.client.login(username="guru_rpl", password=PASSWORD)
        self.assertEqual(self.client.post(reverse("insentif:aksi", args=[k.pk]),
                                          {"aksi": "konfirmasi_manual", "jawaban": "ya"}).status_code, 403)

    def test_halaman_kewajiban_dan_kewajiban_saya(self):
        self.siswa(1)
        self.client.login(username="humas", password=PASSWORD)
        r = self.client.get(reverse("insentif:kewajiban"))
        self.assertContains(r, "Budi")
        self.assertContains(r, "Rp800.000")
        self.assertContains(r, "Rp1.000.000")
        self.assertEqual(self.client.get(reverse("insentif:kewajiban") + "?format=xlsx").status_code, 200)
        self.client.login(username="guru_rpl", password=PASSWORD)
        r = self.client.get(reverse("insentif:kewajiban_saya"))
        self.assertContains(r, "Siswa 1")
        self.assertContains(r, self.prk.kode_ref)
        self.assertContains(r, "Kewajiban Rekrut Saya")
        self.assertEqual(self.client.get(reverse("insentif:kewajiban")).status_code, 403)  # anggota: hanya miliknya
        self.client.login(username="kepsek", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("insentif:kewajiban_saya")).status_code, 404)

    def test_centang_wajib_di_tim_membuat_link_perekrut(self):
        self.client.login(username="humas", password=PASSWORD)
        self.client.post(reverse("tim:tambah"), {"nama": "Guru Baru", "username": "guru_baru", "peran": "anggota",
                                                 "wajib_rekrut": "on", "password": "Sandi-Panjang-123",
                                                 "jabatan": "Guru Produktif"})
        self.assertTrue(Perekrut.objects.filter(periode=self.p, user__username="guru_baru", kategori="guru").exists())


class KetentuanKewajibanTampilTest(KewajibanGuruTest):
    def test_ketentuan_tampil_di_siswa_bawaan(self):
        self.siswa(1)
        self.client.login(username="guru_rpl", password=PASSWORD)
        r = self.client.get(reverse("insentif:bawaan"))
        self.assertContains(r, "Ketentuan kewajiban guru bersertifikasi")
        self.assertContains(r, "wajib membawa minimal 5 siswa/siswi")
        self.assertContains(r, "Rp200.000 per siswa")
        self.assertContains(r, "Rp400.000")  # contoh kurang 2
        self.assertContains(r, "Rp1.000.000")
        self.assertContains(r, "Kurang 4 siswa × Rp200.000 = <strong>Rp800.000</strong>", html=False)


class KeteranganDaftarUlangTest(KewajibanGuruTest):
    """5 siswa sudah mendaftar, tetapi 1 belum daftar ulang → yang sah baru 4."""

    def test_siswa_belum_daftar_ulang_dijelaskan(self):
        for i in range(1, 5):
            self.siswa(i)
        calon_dari_link(self.p, self.prk, "Siswa Kelima", "081233330555")  # mendaftar, belum daftar ulang
        b = kewajiban.rekap_kewajiban(self.p, self.skema, user=self.guru)[0]
        self.assertEqual((b.n_sah, b.n_proses, b.penggantian, b.penggantian_jika_lancar), (4, 1, 200000, 0))
        self.client.login(username="guru_rpl", password=PASSWORD)
        for nama in ("insentif:bawaan", "insentif:kewajiban_saya"):
            r = self.client.get(reverse(nama))
            self.assertContains(r, "Belum daftar ulang, belum dihitung")
            self.assertContains(r, "masih diproses")
            self.assertContains(r, "kewajiban Anda <strong>terpenuhi</strong>", html=False)
            self.assertContains(r, "Setiap siswa yang tidak daftar ulang menambah penggantian Rp200.000")
            self.assertContains(r, "1 orang tidak daftar ulang → yang sah hanya 4")
            self.assertContains(r, "lebih dari 5 siswa")
