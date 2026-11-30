import secrets

from django.db import models
from django.urls import reverse

from apps.core.choices import JenisSumber
from apps.core.models import BaseModel, DataPeriodeMixin, SekolahScopedModel

# Tanpa huruf/angka yang mirip (0/o, 1/l/i) agar mudah diketik ulang dari brosur.
HURUF_KODE = "abcdefghjkmnpqrstuvwxyz23456789"


def buat_kode_unik():
    return "".join(secrets.choice(HURUF_KODE) for _ in range(8))


class SekolahAsal(SekolahScopedModel):
    """MTs/SMP sasaran promosi (milik sekolah tenant)."""

    class Jenjang(models.TextChoices):
        MTS = "MTs", "MTs"
        SMP = "SMP", "SMP"
        LAINNYA = "lainnya", "Lainnya"

    class Prioritas(models.TextChoices):
        TINGGI = "tinggi", "Tinggi"
        SEDANG = "sedang", "Sedang"
        RENDAH = "rendah", "Rendah"

    nama = models.CharField("nama sekolah", max_length=150)
    jenjang = models.CharField("jenjang", max_length=10, choices=Jenjang.choices, default=Jenjang.MTS)
    alamat = models.TextField("alamat", blank=True)
    kecamatan = models.CharField("kecamatan", max_length=100, blank=True)
    kabupaten = models.CharField("kabupaten/kota", max_length=100, blank=True)
    nama_kontak = models.CharField("nama kontak (guru BK/kepala)", max_length=100, blank=True)
    no_wa_kontak = models.CharField("no. WA kontak", max_length=20, blank=True)
    prioritas = models.CharField("prioritas", max_length=10, choices=Prioritas.choices, default=Prioritas.SEDANG)
    catatan = models.TextField("catatan", blank=True)

    class Meta:
        verbose_name = "sekolah asal"
        verbose_name_plural = "sekolah asal"
        ordering = ["nama"]
        constraints = [models.UniqueConstraint(fields=["sekolah", "nama"], name="sekolah_asal_unik_per_sekolah")]

    def __str__(self):
        return self.nama


class Sumber(DataPeriodeMixin, SekolahScopedModel):
    """Kampanye promosi yang dilacak lewat kode unik / QR Code."""

    periode = models.ForeignKey(
        "sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="sumber_set", verbose_name="periode"
    )
    jenis = models.CharField("jenis", max_length=20, choices=JenisSumber.choices)
    nama = models.CharField(
        "nama sumber", max_length=150, help_text='Contoh: "Kunjungan MTs X 12 Feb", "Brosur Gelombang 1 – Kec. Contoh"'
    )
    sekolah_asal = models.ForeignKey(
        SekolahAsal, on_delete=models.SET_NULL, null=True, blank=True, related_name="sumber_set",
        verbose_name="sekolah asal terkait",
    )
    tanggal = models.DateField("tanggal", null=True, blank=True)
    biaya = models.PositiveIntegerField("biaya (Rp)", default=0, help_text="Untuk menghitung biaya per calon.")
    kode_unik = models.SlugField("kode unik", max_length=12, unique=True, editable=False)
    is_aktif = models.BooleanField("aktif", default=True, help_text="Sumber nonaktif tidak lagi dicatat dari QR/link.")

    class Meta:
        verbose_name = "sumber promosi"
        verbose_name_plural = "sumber promosi"
        ordering = ["-tanggal", "-created_at"]

    def __str__(self):
        return self.nama

    def save(self, *args, **kwargs):
        if not self.kode_unik:
            kode = buat_kode_unik()
            while Sumber.objects.filter(kode_unik=kode).exists():
                kode = buat_kode_unik()
            self.kode_unik = kode
        super().save(*args, **kwargs)

    @property
    def path_pelacakan(self):
        """/s/<slug>/minat/?src=<kode> (tanpa domain)."""
        return reverse("publik:minat", kwargs={"slug": self.sekolah.slug}) + f"?src={self.kode_unik}"


# ---------------------------------------------------------------- Konten halaman promosi publik (Tahap 5)

IKON_FITUR = [
    ("sertifikat", "Sertifikat/kompetensi"),
    ("industri", "Mitra industri"),
    ("laptop", "Lab & teknologi"),
    ("prestasi", "Prestasi"),
    ("beasiswa", "Beasiswa"),
    ("asrama", "Asrama"),
    ("masjid", "Keagamaan"),
    ("buku", "Akademik"),
    ("bus", "Antar-jemput/lokasi"),
    ("globe", "Wawasan global"),
    ("hati", "Karakter"),
    ("bintang", "Lainnya"),
]


class KontenPromosi(BaseModel):
    """Konten landing page /s/<slug>/ yang diedit admin sekolah (satu per sekolah)."""

    sekolah = models.OneToOneField("sekolah.Sekolah", on_delete=models.CASCADE, related_name="konten_promosi",
                                   verbose_name="sekolah")
    hero_judul = models.CharField(
        "judul utama", max_length=120, blank=True,
        help_text="Apit kata dengan *bintang* agar berwarna kuning, mis. “Sekolah *Unggul* & Berakhlak”.",
    )
    hero_subjudul = models.CharField("slogan / subjudul", max_length=250, blank=True)
    hero_gambar = models.ImageField("gambar hero", upload_to="promosi/hero/", blank=True)
    keunggulan = models.JSONField("keunggulan", default=list, blank=True,
                                  help_text="Daftar {ikon, judul, deskripsi}.")
    tentang = models.TextField("tentang sekolah", blank=True)
    video_url = models.URLField("video profil (YouTube)", blank=True)
    pesantren_asrama = models.TextField("kehidupan asrama", blank=True,
                                        help_text="Tampil hanya bila sekolah ditandai di lingkungan pesantren.")
    pesantren_keagamaan = models.TextField("program keagamaan", blank=True)
    meta_judul = models.CharField("judul saat dibagikan (SEO)", max_length=70, blank=True)
    meta_deskripsi = models.CharField("deskripsi saat dibagikan (SEO)", max_length=160, blank=True)
    og_gambar = models.ImageField("gambar saat dibagikan di WA", upload_to="promosi/og/", blank=True,
                                  help_text="Ideal 1200×630 piksel.")

    class Meta:
        verbose_name = "konten promosi"
        verbose_name_plural = "konten promosi"

    def __str__(self):
        return f"Konten {self.sekolah}"

    @property
    def daftar_keunggulan(self):
        return [k for k in (self.keunggulan or []) if isinstance(k, dict) and k.get("judul")]


class FotoGaleri(SekolahScopedModel):
    gambar = models.ImageField("foto", upload_to="promosi/galeri/")
    keterangan = models.CharField("keterangan", max_length=150, blank=True)
    urutan = models.PositiveSmallIntegerField("urutan", default=0)

    class Meta:
        verbose_name = "foto galeri"
        verbose_name_plural = "galeri"
        ordering = ["urutan", "-created_at"]

    def __str__(self):
        return self.keterangan or f"Foto {self.pk}"


class Testimoni(SekolahScopedModel):
    nama = models.CharField("nama", max_length=100)
    keterangan = models.CharField("keterangan", max_length=150, blank=True,
                                  help_text="Mis. “Alumni RPL 2023, kini Web Developer”.")
    isi = models.TextField("testimoni")
    foto = models.ImageField("foto", upload_to="promosi/testimoni/", blank=True)
    urutan = models.PositiveSmallIntegerField("urutan", default=0)
    is_tampil = models.BooleanField("tampilkan", default=True)

    class Meta:
        verbose_name = "testimoni"
        verbose_name_plural = "testimoni"
        ordering = ["urutan", "-created_at"]

    def __str__(self):
        return self.nama


class FAQ(SekolahScopedModel):
    pertanyaan = models.CharField("pertanyaan", max_length=250)
    jawaban = models.TextField("jawaban")
    urutan = models.PositiveSmallIntegerField("urutan", default=0)

    class Meta:
        verbose_name = "FAQ"
        verbose_name_plural = "FAQ"
        ordering = ["urutan", "pk"]

    def __str__(self):
        return self.pertanyaan
