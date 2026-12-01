import datetime
import math
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone

from apps.core.models import BaseModel, DataPeriodeMixin, SekolahScopedModel

validasi_warna = RegexValidator(r"^#[0-9a-fA-F]{6}$", "Gunakan format warna hex, mis. #059669.")
validasi_rasio = [
    MinValueValidator(Decimal("0.01"), "Rasio minimal 0,01."),
    MaxValueValidator(Decimal("1"), "Rasio maksimal 1."),
]


class Sekolah(BaseModel):
    """Induk (tenant). Satu instalasi SIREKRUT melayani banyak sekolah."""

    class Jenjang(models.TextChoices):
        SMK = "SMK", "SMK"
        SMA = "SMA", "SMA"
        MA = "MA", "MA"
        SMP = "SMP", "SMP"
        MTS = "MTs", "MTs"

    class StatusLangganan(models.TextChoices):
        TRIAL = "trial", "Trial"
        AKTIF = "aktif", "Aktif"
        NONAKTIF = "nonaktif", "Nonaktif"

    class WaMode(models.TextChoices):
        LINK = "link", "Link wa.me (manual)"
        GATEWAY = "gateway", "Gateway API (otomatis)"

    nama = models.CharField("nama sekolah", max_length=150)
    slug = models.SlugField(
        "slug",
        max_length=60,
        unique=True,
        help_text="Dipakai di alamat halaman publik, mis. /s/<slug>/. Huruf kecil, angka, tanda minus.",
    )
    jenjang = models.CharField("jenjang", max_length=5, choices=Jenjang.choices, default=Jenjang.SMK)
    alamat = models.TextField("alamat", blank=True)
    kabupaten = models.CharField("kabupaten/kota", max_length=100, blank=True)
    no_wa_humas = models.CharField("no. WA Humas", max_length=20, blank=True)
    email = models.EmailField("email", blank=True)
    logo = models.ImageField("logo", upload_to="sekolah/logo/", blank=True)
    warna_utama = models.CharField("warna utama", max_length=7, default="#059669", validators=[validasi_warna])
    deskripsi_singkat = models.TextField("deskripsi singkat", blank=True)
    brosur_pdf = models.FileField(
        "brosur digital (PDF)", upload_to="sekolah/brosur/", blank=True,
        help_text="Diunduh calon setelah mengisi form minat. Maks. 5 MB.",
    )
    is_pesantren = models.BooleanField("di lingkungan pesantren", default=False)
    buka_daftar_perekrut = models.BooleanField(
        "buka pendaftaran relawan/perekrut", default=True,
        help_text="Formulir publik bagi alumni, guru BK, wali santri, dll. untuk mendaftar sebagai perekrut.")
    status_langganan = models.CharField(
        "status langganan", max_length=10, choices=StatusLangganan.choices, default=StatusLangganan.TRIAL
    )
    tgl_berakhir_langganan = models.DateField("langganan berakhir", null=True, blank=True)
    wa_mode = models.CharField("mode WhatsApp", max_length=10, choices=WaMode.choices, default=WaMode.LINK)
    # Rahasia: tidak pernah ditampilkan kembali di UI (lihat SekolahForm).
    wa_token = models.CharField("token gateway WA", max_length=255, blank=True)
    wa_gateway = models.CharField("penyedia gateway", max_length=10, default="fonnte",
                                  choices=[("fonnte", "Fonnte"), ("wablas", "Wablas")])
    wa_gateway_url = models.URLField("URL server gateway", blank=True,
                                     help_text="Wajib untuk Wablas, mis. https://solo.wablas.com. Fonnte: kosongkan.")
    wa_jeda_detik = models.PositiveSmallIntegerField(
        "jeda antar pesan (detik)", default=20,
        help_text="Jeda antar pesan otomatis agar nomor tidak dianggap spam (disarankan ≥ 15).")
    wa_batas_harian = models.PositiveSmallIntegerField("batas pesan otomatis per hari", default=150)

    HARI_TRIAL = 30

    class Meta:
        verbose_name = "sekolah"
        verbose_name_plural = "sekolah"
        ordering = ["nama"]

    def __str__(self):
        return self.nama

    def save(self, *args, **kwargs):
        # Sekolah baru otomatis trial 30 hari (SPEC 7.10)
        if not self.pk and self.status_langganan == self.StatusLangganan.TRIAL and not self.tgl_berakhir_langganan:
            self.tgl_berakhir_langganan = timezone.localdate() + datetime.timedelta(days=self.HARI_TRIAL)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        """Pendaftaran (dan berkas privatnya) dihapus dulu: FK jurusan pilihan memakai PROTECT."""
        from django.apps import apps

        with transaction.atomic():
            for p in apps.get_model("pendaftaran", "Pendaftaran").objects.filter(sekolah=self):
                for b in p.berkas.all():
                    b.file.delete(save=False)
                p.delete()
            return super().delete(*args, **kwargs)

    # ----- Langganan

    @property
    def status_efektif(self):
        """'trial' | 'aktif' | 'habis' | 'nonaktif'."""
        if self.status_langganan == self.StatusLangganan.NONAKTIF:
            return "nonaktif"
        if self.tgl_berakhir_langganan and self.tgl_berakhir_langganan < timezone.localdate():
            return "habis"
        return self.status_langganan

    @property
    def sisa_hari_langganan(self):
        if not self.tgl_berakhir_langganan:
            return None
        return (self.tgl_berakhir_langganan - timezone.localdate()).days

    @property
    def is_hanya_baca(self):
        return self.status_efektif in ("habis", "nonaktif")

    @property
    def is_gateway_wa(self):
        return self.wa_mode == self.WaMode.GATEWAY and bool(self.wa_token) and not self.is_hanya_baca

    def get_absolute_url(self):
        return reverse("publik:halaman_sekolah", kwargs={"slug": self.slug})

    @property
    def periode_aktif(self):
        if not self.pk:
            return None
        if not hasattr(self, "_periode_aktif_cache"):
            self._periode_aktif_cache = PeriodeRekrutmen.objects.filter(sekolah=self, is_aktif=True).first()
        return self._periode_aktif_cache


class PeriodeRekrutmen(SekolahScopedModel):
    """Contoh: "SPMB 2027/2028". Semua target & data mengacu ke periode aktif."""

    nama = models.CharField("nama periode", max_length=100, help_text='Contoh: "SPMB 2027/2028"')
    tgl_mulai = models.DateField("tanggal mulai")
    tgl_selesai = models.DateField("tanggal selesai")
    is_aktif = models.BooleanField(
        "periode aktif", default=False, help_text="Hanya satu periode yang aktif per sekolah."
    )
    target_total = models.PositiveIntegerField("target murid baru", default=0)
    rasio_daftar = models.DecimalField(
        "rasio calon → mendaftar",
        max_digits=4,
        decimal_places=3,
        default=Decimal("0.35"),
        validators=validasi_rasio,
    )
    rasio_daftar_ulang = models.DecimalField(
        "rasio mendaftar → daftar ulang",
        max_digits=4,
        decimal_places=3,
        default=Decimal("0.85"),
        validators=validasi_rasio,
    )

    class Meta:
        verbose_name = "periode rekrutmen"
        verbose_name_plural = "periode rekrutmen"
        ordering = ["-tgl_mulai"]
        constraints = [
            models.UniqueConstraint(fields=["sekolah", "nama"], name="periode_nama_unik_per_sekolah"),
        ]

    def __str__(self):
        return self.nama

    @property
    def kebutuhan_calon(self):
        """Jumlah calon yang harus terdata agar target tercapai."""
        pembagi = Decimal(self.rasio_daftar) * Decimal(self.rasio_daftar_ulang)
        if not pembagi or not self.target_total:
            return 0
        return math.ceil(Decimal(self.target_total) / pembagi)

    @property
    def total_kuota(self):
        return self.kuotajurusan_set.aggregate(t=models.Sum("kuota"))["t"] or 0

    def clean(self):
        if self.tgl_mulai and self.tgl_selesai and self.tgl_selesai < self.tgl_mulai:
            raise ValidationError({"tgl_selesai": "Tanggal selesai tidak boleh sebelum tanggal mulai."})

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.is_aktif:
                PeriodeRekrutmen.objects.filter(sekolah_id=self.sekolah_id, is_aktif=True).exclude(
                    pk=self.pk
                ).update(is_aktif=False)
            super().save(*args, **kwargs)


class Jurusan(SekolahScopedModel):
    kode = models.CharField("kode", max_length=10)
    nama = models.CharField("nama jurusan", max_length=100)
    deskripsi = models.TextField("deskripsi", blank=True)
    keunggulan = models.TextField("keunggulan", blank=True, help_text="Satu keunggulan per baris.")
    prospek_kerja = models.TextField("prospek kerja", blank=True,
                                     help_text="Pisahkan dengan koma atau baris baru, mis. “Web Developer, Admin Jaringan”.")
    foto = models.ImageField("foto", upload_to="sekolah/jurusan/", blank=True)
    urutan = models.PositiveSmallIntegerField("urutan tampil", default=0)
    is_aktif = models.BooleanField("aktif", default=True)

    class Meta:
        verbose_name = "jurusan"
        verbose_name_plural = "jurusan"
        ordering = ["urutan", "kode"]
        constraints = [
            models.UniqueConstraint(fields=["sekolah", "kode"], name="jurusan_kode_unik_per_sekolah"),
        ]

    def __str__(self):
        return f"{self.kode} – {self.nama}"

    @property
    def daftar_keunggulan(self):
        return [b.strip() for b in self.keunggulan.splitlines() if b.strip()]

    @property
    def daftar_prospek(self):
        import re

        return [b.strip() for b in re.split(r"[,\n]", self.prospek_kerja or "") if b.strip()]


# Alias nama lama: dirujuk oleh migrasi 0001_initial, jangan dihapus.
_DataPeriodeMixin = DataPeriodeMixin


class KuotaJurusan(_DataPeriodeMixin, SekolahScopedModel):
    periode = models.ForeignKey(PeriodeRekrutmen, on_delete=models.CASCADE, verbose_name="periode")
    jurusan = models.ForeignKey(Jurusan, on_delete=models.CASCADE, verbose_name="jurusan")
    kuota = models.PositiveIntegerField("kuota", default=0)

    class Meta:
        verbose_name = "kuota jurusan"
        verbose_name_plural = "kuota jurusan"
        ordering = ["jurusan__urutan", "jurusan__kode"]
        constraints = [
            models.UniqueConstraint(fields=["periode", "jurusan"], name="kuota_unik_per_periode_jurusan"),
        ]

    def __str__(self):
        return f"{self.jurusan.kode} ({self.periode}): {self.kuota}"

    def clean(self):
        if self.periode_id and self.jurusan_id and self.periode.sekolah_id != self.jurusan.sekolah_id:
            raise ValidationError("Jurusan dan periode harus milik sekolah yang sama.")

    def save(self, *args, **kwargs):
        if self.periode_id and self.jurusan_id and self.periode.sekolah_id != self.jurusan.sekolah_id:
            raise ValidationError("Jurusan dan periode harus milik sekolah yang sama.")
        super().save(*args, **kwargs)


class Gelombang(_DataPeriodeMixin, SekolahScopedModel):
    periode = models.ForeignKey(PeriodeRekrutmen, on_delete=models.CASCADE, verbose_name="periode")
    nama = models.CharField("nama gelombang", max_length=50, help_text='Contoh: "Gelombang 1"')
    tgl_buka = models.DateField("tanggal buka")
    tgl_tutup = models.DateField("tanggal tutup")
    biaya_pendaftaran = models.PositiveIntegerField("biaya pendaftaran (Rp)", default=0)
    keterangan = models.TextField("keterangan", blank=True)

    class Meta:
        verbose_name = "gelombang"
        verbose_name_plural = "gelombang"
        ordering = ["tgl_buka"]

    def __str__(self):
        return f"{self.nama} ({self.periode})"

    def clean(self):
        if self.tgl_buka and self.tgl_tutup and self.tgl_tutup < self.tgl_buka:
            raise ValidationError({"tgl_tutup": "Tanggal tutup tidak boleh sebelum tanggal buka."})
