"""Pendaftaran online (SPEC bag. 7.7)."""
import os
import secrets

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.utils import timezone
from django.utils.deconstruct import deconstructible
from django.utils.functional import cached_property

from apps.core.models import DataPeriodeMixin, SekolahScopedModel


@deconstructible
class PenyimpananPrivat(FileSystemStorage):
    """Folder di luar MEDIA_ROOT; tidak punya URL publik (dilayani lewat view berizin)."""

    @cached_property
    def base_location(self):
        return settings.PRIVATE_MEDIA_ROOT

    @cached_property
    def location(self):
        return os.path.abspath(self.base_location)

    @cached_property
    def base_url(self):
        return None


class StatusPendaftaran(models.TextChoices):
    DRAFT = "draft", "Draft (belum dikirim)"
    MENUNGGU = "menunggu_verifikasi", "Menunggu verifikasi"
    TERVERIFIKASI = "terverifikasi", "Terverifikasi"
    DITERIMA = "diterima", "Diterima"
    DAFTAR_ULANG = "daftar_ulang", "Daftar ulang"
    DITOLAK = "ditolak", "Ditolak"
    MUNDUR = "mengundurkan_diri", "Mengundurkan diri"


# Status yang "menempati" kuota jurusan
STATUS_AKTIF = {StatusPendaftaran.MENUNGGU, StatusPendaftaran.TERVERIFIKASI, StatusPendaftaran.DITERIMA,
                StatusPendaftaran.DAFTAR_ULANG}

# Alur perubahan status yang sah (panel panitia)
TRANSISI = {
    StatusPendaftaran.MENUNGGU: {StatusPendaftaran.TERVERIFIKASI, StatusPendaftaran.DITOLAK, StatusPendaftaran.MUNDUR},
    StatusPendaftaran.TERVERIFIKASI: {StatusPendaftaran.DITERIMA, StatusPendaftaran.DITOLAK, StatusPendaftaran.MUNDUR,
                                      StatusPendaftaran.MENUNGGU},
    StatusPendaftaran.DITERIMA: {StatusPendaftaran.DAFTAR_ULANG, StatusPendaftaran.MUNDUR,
                                 StatusPendaftaran.TERVERIFIKASI},
    StatusPendaftaran.DAFTAR_ULANG: {StatusPendaftaran.DITERIMA, StatusPendaftaran.MUNDUR},
    StatusPendaftaran.DITOLAK: {StatusPendaftaran.MENUNGGU},
    StatusPendaftaran.MUNDUR: {StatusPendaftaran.MENUNGGU},
    StatusPendaftaran.DRAFT: set(),
}

AGAMA = [(a, a) for a in ("Islam", "Kristen", "Katolik", "Hindu", "Buddha", "Konghucu")]
PENGHASILAN = [
    ("", "— Tidak diisi —"),
    ("<1jt", "Kurang dari Rp1 juta"),
    ("1-2jt", "Rp1–2 juta"),
    ("2-3jt", "Rp2–3 juta"),
    ("3-5jt", "Rp3–5 juta"),
    (">5jt", "Lebih dari Rp5 juta"),
    ("tidak_ada", "Tidak berpenghasilan"),
]
UKURAN_SERAGAM = [("", "— Pilih —")] + [(u, u) for u in ("S", "M", "L", "XL", "XXL", "XXXL")]


def buat_token():
    return secrets.token_urlsafe(24)


class Pendaftaran(DataPeriodeMixin, SekolahScopedModel):
    periode = models.ForeignKey("sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="pendaftaran_set",
                                verbose_name="periode")
    gelombang = models.ForeignKey("sekolah.Gelombang", on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name="pendaftaran_set", verbose_name="gelombang")
    calon = models.OneToOneField("calon.Calon", on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="pendaftaran", verbose_name="calon")
    no_pendaftaran = models.CharField("no. pendaftaran", max_length=30, blank=True, db_index=True)
    status = models.CharField("status", max_length=25, choices=StatusPendaftaran.choices,
                              default=StatusPendaftaran.DRAFT)
    token_draft = models.CharField(max_length=64, unique=True, default=buat_token, editable=False)
    kode_src = models.CharField(max_length=20, blank=True, editable=False)
    kode_ref = models.CharField(max_length=20, blank=True, editable=False)

    # --- Data siswa
    nama_lengkap = models.CharField("nama lengkap", max_length=150)
    jenis_kelamin = models.CharField("jenis kelamin", max_length=1, choices=[("L", "Laki-laki"), ("P", "Perempuan")])
    nisn = models.CharField("NISN", max_length=10, blank=True)
    nik = models.CharField("NIK", max_length=16, blank=True)
    tempat_lahir = models.CharField("tempat lahir", max_length=100)
    tanggal_lahir = models.DateField("tanggal lahir")
    agama = models.CharField("agama", max_length=20, choices=AGAMA, default="Islam")
    anak_ke = models.PositiveSmallIntegerField("anak ke-", null=True, blank=True)
    alamat_lengkap = models.TextField("alamat lengkap (jalan/dusun, RT/RW)")
    desa = models.CharField("desa/kelurahan", max_length=100)
    kecamatan = models.CharField("kecamatan", max_length=100)
    kabupaten = models.CharField("kabupaten/kota", max_length=100)
    asal_sekolah = models.CharField("asal sekolah (MTs/SMP)", max_length=150)
    tahun_lulus = models.PositiveSmallIntegerField("tahun lulus", null=True, blank=True)

    # --- Data orang tua / wali
    nama_ayah = models.CharField("nama ayah", max_length=150, blank=True)
    pekerjaan_ayah = models.CharField("pekerjaan ayah", max_length=100, blank=True)
    penghasilan_ayah = models.CharField("penghasilan ayah", max_length=12, choices=PENGHASILAN, blank=True)
    no_wa_ayah = models.CharField("no. WA ayah", max_length=20, blank=True)
    nama_ibu = models.CharField("nama ibu", max_length=150, blank=True)
    pekerjaan_ibu = models.CharField("pekerjaan ibu", max_length=100, blank=True)
    penghasilan_ibu = models.CharField("penghasilan ibu", max_length=12, choices=PENGHASILAN, blank=True)
    no_wa_ibu = models.CharField("no. WA ibu", max_length=20, blank=True)
    nama_wali = models.CharField("nama wali (bila bukan ayah/ibu)", max_length=150, blank=True)
    hubungan_wali = models.CharField("hubungan dengan siswa", max_length=50, blank=True)
    pekerjaan_wali = models.CharField("pekerjaan wali", max_length=100, blank=True)
    no_wa_wali = models.CharField("no. WA wali", max_length=20, blank=True)
    no_wa_utama = models.CharField("no. WA utama untuk dihubungi", max_length=20)
    persetujuan_data = models.BooleanField("persetujuan orang tua/wali", default=False)

    # --- Pilihan jurusan
    jurusan_pilihan_1 = models.ForeignKey("sekolah.Jurusan", on_delete=models.PROTECT, null=True, related_name="+",
                                          verbose_name="jurusan pilihan 1")
    jurusan_pilihan_2 = models.ForeignKey("sekolah.Jurusan", on_delete=models.SET_NULL, null=True, blank=True,
                                          related_name="+", verbose_name="jurusan pilihan 2")
    jurusan_diterima = models.ForeignKey("sekolah.Jurusan", on_delete=models.SET_NULL, null=True, blank=True,
                                         related_name="+", verbose_name="diterima di jurusan")
    ukuran_seragam = models.CharField("ukuran seragam", max_length=5, choices=UKURAN_SERAGAM, blank=True)

    # --- Panitia
    catatan_panitia = models.TextField("catatan internal panitia", blank=True)
    pesan_untuk_pendaftar = models.TextField("pesan untuk pendaftar", blank=True,
                                             help_text="Tampil di halaman cek status.")
    diajukan_pada = models.DateTimeField("dikirim pada", null=True, blank=True)
    tgl_daftar_ulang = models.DateField("tanggal daftar ulang", null=True, blank=True)
    langkah_terakhir = models.PositiveSmallIntegerField(default=1, editable=False)

    class Meta:
        verbose_name = "pendaftaran"
        verbose_name_plural = "pendaftaran"
        ordering = ["-diajukan_pada", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["sekolah", "no_pendaftaran"], condition=~models.Q(no_pendaftaran=""),
                                    name="no_pendaftaran_unik_per_sekolah"),
        ]

    def __str__(self):
        return f"{self.no_pendaftaran or 'DRAFT'} – {self.nama_lengkap}"

    @property
    def is_draft(self):
        return self.status == StatusPendaftaran.DRAFT

    @property
    def jurusan_efektif(self):
        return self.jurusan_diterima or self.jurusan_pilihan_1

    @property
    def nama_wali_utama(self):
        return self.nama_wali or self.nama_ayah or self.nama_ibu

    @property
    def status_tersedia(self):
        return [(s, StatusPendaftaran(s).label) for s in StatusPendaftaran.values if s in TRANSISI.get(self.status, set())]


class BerkasPendaftaran(SekolahScopedModel):
    class Jenis(models.TextChoices):
        KK = "kk", "Kartu Keluarga"
        AKTA = "akta", "Akta kelahiran"
        FOTO = "foto", "Pas foto"
        IJAZAH = "ijazah", "Ijazah / SKL"
        RAPOR = "rapor", "Rapor"
        LAINNYA = "lainnya", "Lainnya (sertifikat, KIP, dll.)"

    class StatusVerifikasi(models.TextChoices):
        MENUNGGU = "menunggu", "Menunggu"
        VALID = "valid", "Valid"
        DITOLAK = "ditolak", "Perlu diperbaiki"

    pendaftaran = models.ForeignKey(Pendaftaran, on_delete=models.CASCADE, related_name="berkas",
                                    verbose_name="pendaftaran")
    jenis = models.CharField("jenis", max_length=10, choices=Jenis.choices)
    file = models.FileField("berkas", upload_to="pendaftaran/%Y/%m/", storage=PenyimpananPrivat())
    nama_asli = models.CharField(max_length=200, blank=True)
    status_verifikasi = models.CharField("status verifikasi", max_length=10, choices=StatusVerifikasi.choices,
                                         default=StatusVerifikasi.MENUNGGU)
    catatan = models.CharField("catatan", max_length=250, blank=True)

    class Meta:
        verbose_name = "berkas pendaftaran"
        verbose_name_plural = "berkas pendaftaran"
        ordering = ["jenis"]
        constraints = [models.UniqueConstraint(fields=["pendaftaran", "jenis"], name="satu_berkas_per_jenis")]

    def __str__(self):
        return f"{self.get_jenis_display()} – {self.pendaftaran}"

    def save(self, *args, **kwargs):
        self.sekolah_id = self.pendaftaran.sekolah_id
        super().save(*args, **kwargs)

    @property
    def is_gambar(self):
        return self.file.name.lower().endswith((".jpg", ".jpeg", ".png"))


# Berkas yang wajib diunggah sebelum pendaftaran bisa dikirim / diverifikasi
BERKAS_WAJIB = [BerkasPendaftaran.Jenis.KK, BerkasPendaftaran.Jenis.AKTA, BerkasPendaftaran.Jenis.FOTO]


class RiwayatStatusPendaftaran(SekolahScopedModel):
    """Audit: siapa mengubah status pendaftaran dan kapan (SPEC bag. 9)."""

    pendaftaran = models.ForeignKey(Pendaftaran, on_delete=models.CASCADE, related_name="riwayat_status")
    waktu = models.DateTimeField(default=timezone.now)
    petugas = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="+")
    status_lama = models.CharField(max_length=25, choices=StatusPendaftaran.choices, blank=True)
    status_baru = models.CharField(max_length=25, choices=StatusPendaftaran.choices)
    catatan = models.TextField(blank=True)

    class Meta:
        verbose_name = "riwayat status pendaftaran"
        verbose_name_plural = "riwayat status pendaftaran"
        ordering = ["-waktu", "-pk"]

    def save(self, *args, **kwargs):
        self.sekolah_id = self.pendaftaran.sekolah_id
        super().save(*args, **kwargs)
