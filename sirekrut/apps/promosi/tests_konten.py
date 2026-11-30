"""Test Tahap 5: konten & halaman promosi publik."""
import datetime
import io
import pathlib
import re

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.template import Context, Template
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.akun.models import Peran
from apps.core.testing import PASSWORD, buat_jurusan, buat_periode, buat_sekolah, buat_user
from apps.core.utils import youtube_embed
from apps.sekolah.models import Gelombang, KuotaJurusan

from .models import FAQ, FotoGaleri, KontenPromosi, Testimoni


def gambar(nama="foto.png", ukuran=(40, 30)):
    buf = io.BytesIO()
    Image.new("RGB", ukuran, "green").save(buf, "PNG")
    return SimpleUploadedFile(nama, buf.getvalue(), content_type="image/png")


class HelperTest(SimpleTestCase):
    def test_youtube_embed(self):
        e = "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
        for url in ("https://youtu.be/dQw4w9WgXcQ", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10",
                    "https://m.youtube.com/shorts/dQw4w9WgXcQ", "https://youtube.com/embed/dQw4w9WgXcQ"):
            self.assertEqual(youtube_embed(url), e, url)
        for url in ("", "https://vimeo.com/123", "https://youtube.com/watch?v=<script>", "javascript:alert(1)"):
            self.assertEqual(youtube_embed(url), "", url)

    def test_filter_sorot_aman(self):
        t = Template("{% load sirekrut %}{{ x|sorot }}")
        self.assertEqual(t.render(Context({"x": "Sekolah *Unggul* & Berakhlak"})),
                         'Sekolah <span class="text-aksen">Unggul</span> &amp; Berakhlak')
        hasil = t.render(Context({"x": "*<script>alert(1)</script>*"}))
        self.assertNotIn("<script>", hasil)
        self.assertIn("&lt;script&gt;", hasil)

    def test_tidak_ada_nama_sekolah_pilot_di_kode(self):
        """SPEC 13: jangan hardcode nama SMKNJ di kode; semua dari data Sekolah."""
        terlarang = re.compile(r"nurul\s*jadid|smknj", re.I)
        akar = pathlib.Path(settings.BASE_DIR)
        pelanggaran = []
        for folder in ("apps", "templates", "config"):
            for f in (akar / folder).rglob("*"):
                if f.suffix not in (".py", ".html") or "tests" in f.name or "migrations" in f.parts:
                    continue
                if terlarang.search(f.read_text(encoding="utf-8")):
                    pelanggaran.append(str(f.relative_to(akar)))
        self.assertEqual(pelanggaran, [])


class KontenPanelTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah("alfa", nama="SMK Alfa", is_pesantren=True)
        buat_user("humas", Peran.ADMIN_SEKOLAH, self.sekolah)
        self.client.login(username="humas", password=PASSWORD)

    def test_simpan_konten_dan_keunggulan(self):
        r = self.client.post(reverse("promosi:konten_utama"), {
            "hero_judul": "Sekolah *Unggul*", "hero_subjudul": "Cerdas & berakhlak",
            "video_url": "https://youtu.be/dQw4w9WgXcQ",
            "k0_ikon": "industri", "k0_judul": "Mitra industri", "k0_deskripsi": "50+ mitra",
            "k1_ikon": "asrama", "k1_judul": "", "k1_deskripsi": "diabaikan karena judul kosong",
            "k2_ikon": "beasiswa", "k2_judul": "Beasiswa", "k2_deskripsi": "",
        })
        self.assertRedirects(r, reverse("promosi:konten_utama"))
        k = KontenPromosi.objects.get(sekolah=self.sekolah)
        self.assertEqual(k.hero_judul, "Sekolah *Unggul*")
        self.assertEqual(k.keunggulan, [
            {"ikon": "industri", "judul": "Mitra industri", "deskripsi": "50+ mitra"},
            {"ikon": "beasiswa", "judul": "Beasiswa", "deskripsi": ""},
        ])
        # form menampilkan kembali isian lama
        self.assertContains(self.client.get(reverse("promosi:konten_utama")), 'value="Mitra industri"')

    def test_video_bukan_youtube_ditolak(self):
        r = self.client.post(reverse("promosi:konten_utama"), {"video_url": "https://vimeo.com/123"})
        self.assertContains(r, "link video YouTube")

    def test_profil_sekolah_tidak_bisa_ubah_slug_atau_langganan(self):
        r = self.client.post(reverse("promosi:konten_profil"), {
            "nama": "SMK Alfa Baru", "warna_utama": "#1d4ed8", "no_wa_humas": "0812 3333 4444",
            "slug": "dibajak", "status_langganan": "aktif", "is_pesantren": "",
        })
        self.assertRedirects(r, reverse("promosi:konten_profil"))
        self.sekolah.refresh_from_db()
        self.assertEqual((self.sekolah.nama, self.sekolah.warna_utama, self.sekolah.no_wa_humas),
                         ("SMK Alfa Baru", "#1d4ed8", "6281233334444"))
        self.assertEqual((self.sekolah.slug, self.sekolah.status_langganan, self.sekolah.is_pesantren),
                         ("alfa", "trial", True))

    def test_unggah_galeri_beberapa_foto(self):
        r = self.client.post(reverse("promosi:konten_galeri"),
                             {"foto": [gambar("a.png"), gambar("b.png")], "keterangan": "Praktik"})
        self.assertRedirects(r, reverse("promosi:konten_galeri"))
        self.assertEqual(list(FotoGaleri.objects.values_list("keterangan", "sekolah")), [("Praktik", self.sekolah.pk)] * 2)

    def test_unggah_bukan_gambar_ditolak(self):
        r = self.client.post(reverse("promosi:konten_galeri"),
                             {"foto": [SimpleUploadedFile("x.png", b"bukan gambar", content_type="image/png")]})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(FotoGaleri.objects.exists())

    def test_crud_testimoni_dan_faq(self):
        self.client.post(reverse("promosi:konten_testimoni_tambah"), {"nama": "Rina", "isi": "Mantap", "urutan": 0,
                                                                      "is_tampil": "on"})
        self.client.post(reverse("promosi:konten_faq_tambah"), {"pertanyaan": "Ada asrama?", "jawaban": "Ada", "urutan": 0})
        t, f = Testimoni.objects.get(), FAQ.objects.get()
        self.assertEqual((t.sekolah, f.sekolah), (self.sekolah, self.sekolah))
        self.client.post(reverse("promosi:konten_faq_ubah", args=[f.pk]), {"pertanyaan": "Asrama?", "jawaban": "Ya", "urutan": 1})
        f.refresh_from_db()
        self.assertEqual(f.jawaban, "Ya")
        self.client.post(reverse("promosi:konten_testimoni_hapus", args=[t.pk]))
        self.assertFalse(Testimoni.objects.exists())


class HalamanPublikTest(TestCase):
    def setUp(self):
        self.sekolah = buat_sekolah("alfa", nama="SMK Alfa", is_pesantren=True, no_wa_humas="6281200000000",
                                    deskripsi_singkat="Sekolah teknologi di desa")
        self.periode = buat_periode(self.sekolah, nama="SPMB 2027/2028")
        rpl = buat_jurusan(self.sekolah, prospek_kerja="Web Developer, Mobile Developer\nUI Designer")
        KuotaJurusan.objects.create(periode=self.periode, jurusan=rpl, kuota=34)
        hari_ini = timezone.localdate()
        Gelombang.objects.create(periode=self.periode, nama="Gelombang 1", tgl_buka=hari_ini - datetime.timedelta(days=60),
                                 tgl_tutup=hari_ini - datetime.timedelta(days=1), biaya_pendaftaran=100000)
        Gelombang.objects.create(periode=self.periode, nama="Gelombang 2", tgl_buka=hari_ini,
                                 tgl_tutup=hari_ini + datetime.timedelta(days=30), biaya_pendaftaran=150000)
        KontenPromosi.objects.create(
            sekolah=self.sekolah, hero_judul="Sekolah *Unggul*", hero_subjudul="Slogan kami",
            keunggulan=[{"ikon": "industri", "judul": "Mitra industri", "deskripsi": "50+ mitra"}],
            video_url="https://youtu.be/dQw4w9WgXcQ", pesantren_asrama="Asrama nyaman 24 jam",
            tentang="Berdiri sejak lama",
        )
        Testimoni.objects.create(sekolah=self.sekolah, nama="Rina Alumni", isi="Sangat bermanfaat")
        Testimoni.objects.create(sekolah=self.sekolah, nama="Disembunyikan", isi="x", is_tampil=False)
        FAQ.objects.create(sekolah=self.sekolah, pertanyaan="Apakah ada beasiswa?", jawaban="Ada beasiswa prestasi")

    def test_semua_bagian_tampil(self):
        r = self.client.get("/s/alfa/")
        for teks in ('Sekolah <span class="text-aksen">Unggul</span>', "Slogan kami", "Mitra industri",
                     "youtube-nocookie.com/embed/dQw4w9WgXcQ", "Berdiri sejak lama", "Web Developer", "UI Designer",
                     "Kuota 34", "Kehidupan asrama", "Asrama nyaman 24 jam", "Rina Alumni", "Apakah ada beasiswa?",
                     "Sedang dibuka", "Sudah ditutup", "Rp150.000", "Saya Tertarik", "Daftar Sekarang",
                     "Gelombang 2 dibuka", "https://wa.me/6281200000000"):
            with self.subTest(teks=teks):
                self.assertContains(r, teks)
        self.assertNotContains(r, "Disembunyikan")

    def test_bagian_pesantren_hanya_bila_pesantren(self):
        self.sekolah.is_pesantren = False
        self.sekolah.save()
        self.assertNotContains(self.client.get("/s/alfa/"), "Kehidupan asrama")

    @override_settings(SITE_URL="https://sirekrut.contoh.id")
    def test_meta_share_wa(self):
        k = self.sekolah.konten_promosi
        k.og_gambar = gambar("og.png", (120, 63))
        k.save()
        r = self.client.get("/s/alfa/")
        self.assertContains(r, "<title>Penerimaan Murid Baru SPMB 2027/2028 – SMK Alfa</title>", html=False)
        self.assertContains(r, '<meta property="og:title" content="Penerimaan Murid Baru SPMB 2027/2028 – SMK Alfa">')
        self.assertContains(r, '<meta property="og:description" content="Slogan kami">')
        self.assertContains(r, '<meta property="og:image" content="https://sirekrut.contoh.id/media/promosi/og/')
        self.assertContains(r, '<meta property="og:url" content="https://sirekrut.contoh.id/s/alfa/">')
        k.meta_judul, k.meta_deskripsi = "Judul Khusus", "Deskripsi khusus"
        k.save()
        r = self.client.get("/s/alfa/")
        self.assertContains(r, '<meta property="og:title" content="Judul Khusus">')
        self.assertContains(r, '<meta name="description" content="Deskripsi khusus">')

    def test_sekolah_tanpa_konten_tetap_tampil_netral(self):
        s = buat_sekolah("beta", nama="SMA Beta")
        r = self.client.get("/s/beta/")
        self.assertContains(r, 'Bergabung bersama <span class="text-aksen">SMA Beta</span>')
        self.assertNotContains(r, "SMK Alfa")
        self.assertNotContains(r, "Rina Alumni")
        self.assertNotContains(r, "Daftar Sekarang")  # belum ada periode aktif
        self.assertFalse(KontenPromosi.objects.filter(sekolah=s).exists())  # GET tidak membuat data


class IsolasiDanHakAksesKontenTest(TestCase):
    def setUp(self):
        self.a, self.b = buat_sekolah("a"), buat_sekolah("b")
        self.testi_b = Testimoni.objects.create(sekolah=self.b, nama="Testi Rahasia Beta", isi="x")
        self.faq_b = FAQ.objects.create(sekolah=self.b, pertanyaan="FAQ Beta?", jawaban="y")
        self.foto_b = FotoGaleri.objects.create(sekolah=self.b, gambar=gambar())

    def test_isolasi(self):
        buat_user("humas_a", Peran.ADMIN_SEKOLAH, self.a)
        self.client.login(username="humas_a", password=PASSWORD)
        self.assertNotContains(self.client.get(reverse("promosi:konten_testimoni")), "Testi Rahasia Beta")
        for url in (reverse("promosi:konten_testimoni_ubah", args=[self.testi_b.pk]),
                    reverse("promosi:konten_faq_hapus", args=[self.faq_b.pk]),
                    reverse("promosi:konten_galeri_hapus", args=[self.foto_b.pk])):
            self.assertEqual(self.client.get(url).status_code, 404)
        # konten & profil yang diedit selalu milik sekolah sendiri
        self.client.post(reverse("promosi:konten_utama"), {"hero_judul": "Milik A"})
        self.assertEqual(KontenPromosi.objects.get().sekolah, self.a)
        self.assertNotContains(self.client.get("/s/a/"), "Testi Rahasia Beta")

    def test_anggota_dan_kepsek_tidak_bisa_edit_konten(self):
        for username, peran in (("panitia", Peran.ANGGOTA), ("kepsek", Peran.KEPALA_SEKOLAH)):
            buat_user(username, peran, self.b)
            self.client.login(username=username, password=PASSWORD)
            with self.subTest(peran=peran):
                self.assertEqual(self.client.get(reverse("promosi:konten_utama")).status_code, 403)
                self.assertEqual(self.client.get(reverse("promosi:konten_profil")).status_code, 403)
                self.assertEqual(self.client.post(reverse("promosi:konten_galeri"), {"foto": [gambar()]}).status_code, 403)
                self.assertEqual(self.client.get(reverse("promosi:konten_faq_tambah")).status_code, 403)
            self.client.logout()


class SmokeKontenTest(TestCase):
    def test_halaman_render(self):
        s = buat_sekolah()
        buat_periode(s)
        t = Testimoni.objects.create(sekolah=s, nama="X", isi="y")
        f = FAQ.objects.create(sekolah=s, pertanyaan="?", jawaban="!")
        foto = FotoGaleri.objects.create(sekolah=s, gambar=gambar())
        buat_user("humas", Peran.ADMIN_SEKOLAH, s)
        self.client.login(username="humas", password=PASSWORD)
        for url in [reverse("promosi:konten_utama"), reverse("promosi:konten_profil"), reverse("promosi:konten_galeri"),
                    reverse("promosi:konten_galeri_ubah", args=[foto.pk]), reverse("promosi:konten_testimoni"),
                    reverse("promosi:konten_testimoni_tambah"), reverse("promosi:konten_testimoni_ubah", args=[t.pk]),
                    reverse("promosi:konten_faq"), reverse("promosi:konten_faq_ubah", args=[f.pk]),
                    reverse("sekolah:jurusan_tambah"), f"/s/{s.slug}/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
