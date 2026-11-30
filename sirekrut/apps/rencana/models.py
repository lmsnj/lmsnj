"""
Rencana Kerja Humas (fitur unggulan, SPEC bag. 7.2).

- TemplatePetaJalan / TemplateTugas: global, dikelola Super Admin.
- TargetBulanan / TargetSumber / Tugas: milik periode (tenant).
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.utils import timezone
from django.utils.formats import date_format

from apps.core.choices import JenisSumber
from apps.core.models import BaseModel, DataPeriodeMixin, SekolahScopedModel
from apps.core.utils import link_wa

HARI_PERINGATAN = 3  # H-3 sebelum tenggat ditandai "mendekati"


class Kategori(models.TextChoices):
    DATA = "data", "Data & analisis"
    PERSIAPAN = "persiapan", "Persiapan"
    KUNJUNGAN = "kunjungan", "Kunjungan"
    BROSUR = "brosur", "Brosur & materi"
    ACARA = "acara", "Acara/pelatihan"
    REFERENSI = "referensi", "Referensi"
    MEDSOS = "medsos", "Media sosial"
    FOLLOWUP = "followup", "Follow-up"
    PENDAFTARAN = "pendaftaran", "Pendaftaran"
    EVALUASI = "evaluasi", "Evaluasi"


# ---------------------------------------------------------------- Template global


class TemplatePetaJalan(BaseModel):
    nama = models.CharField("nama template", max_length=150, unique=True)
    deskripsi = models.TextField("deskripsi", blank=True)
    is_default = models.BooleanField("template default", default=False)
    is_aktif = models.BooleanField("aktif", default=True)

    class Meta:
        verbose_name = "template peta jalan"
        verbose_name_plural = "template peta jalan"
        ordering = ["-is_default", "nama"]

    def __str__(self):
        return self.nama

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.is_default:
                TemplatePetaJalan.objects.filter(is_default=True).exclude(pk=self.pk).update(is_default=False)
            super().save(*args, **kwargs)


class TemplateTugas(BaseModel):
    template = models.ForeignKey(
        TemplatePetaJalan, on_delete=models.CASCADE, related_name="daftar_tugas", verbose_name="template"
    )
    judul = models.CharField("judul", max_length=200)
    deskripsi = models.TextField("deskripsi", blank=True)
    bulan_relatif = models.SmallIntegerField(
        "bulan relatif",
        validators=[MinValueValidator(-12), MaxValueValidator(0)],
        help_text="Jarak dari bulan terakhir rekrutmen. -7 = 7 bulan sebelumnya, 0 = bulan terakhir.",
    )
    durasi_bulan = models.PositiveSmallIntegerField(
        "durasi (bulan)", default=1, validators=[MinValueValidator(1), MaxValueValidator(6)]
    )
    kategori = models.CharField("kategori", max_length=20, choices=Kategori.choices)
    urutan = models.PositiveSmallIntegerField("urutan", default=0)

    class Meta:
        verbose_name = "template tugas"
        verbose_name_plural = "template tugas"
        ordering = ["template", "bulan_relatif", "urutan"]

    def __str__(self):
        return self.judul


# ---------------------------------------------------------------- Target per periode


class TargetBulanan(DataPeriodeMixin, SekolahScopedModel):
    periode = models.ForeignKey(
        "sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="target_bulanan", verbose_name="periode"
    )
    bulan = models.DateField("bulan", help_text="Disimpan sebagai tanggal 1.")
    target_calon_kumulatif = models.PositiveIntegerField("target calon (kumulatif)", default=0)
    target_pendaftar_kumulatif = models.PositiveIntegerField("target pendaftar (kumulatif)", default=0)

    class Meta:
        verbose_name = "target bulanan"
        verbose_name_plural = "target bulanan"
        ordering = ["bulan"]
        constraints = [models.UniqueConstraint(fields=["periode", "bulan"], name="target_bulanan_unik")]

    def __str__(self):
        return f"{date_format(self.bulan, 'YEAR_MONTH_FORMAT')}: {self.target_calon_kumulatif} calon"

    def save(self, *args, **kwargs):
        if self.bulan:
            self.bulan = self.bulan.replace(day=1)
        super().save(*args, **kwargs)


class TargetSumber(DataPeriodeMixin, SekolahScopedModel):
    periode = models.ForeignKey(
        "sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="target_sumber", verbose_name="periode"
    )
    jenis_sumber = models.CharField("jenis sumber", max_length=20, choices=JenisSumber.choices)
    target_calon = models.PositiveIntegerField("target calon", default=0)

    class Meta:
        verbose_name = "target per sumber"
        verbose_name_plural = "target per sumber"
        ordering = ["-target_calon"]
        constraints = [models.UniqueConstraint(fields=["periode", "jenis_sumber"], name="target_sumber_unik")]

    def __str__(self):
        return f"{self.get_jenis_sumber_display()}: {self.target_calon}"


# ---------------------------------------------------------------- Tugas


class Tugas(DataPeriodeMixin, SekolahScopedModel):
    class Status(models.TextChoices):
        BELUM = "belum", "Belum"
        PROSES = "proses", "Proses"
        SELESAI = "selesai", "Selesai"

    periode = models.ForeignKey(
        "sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="tugas", verbose_name="periode"
    )
    template_tugas = models.ForeignKey(
        TemplateTugas, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
        related_name="+", verbose_name="dari template",
    )
    judul = models.CharField("judul", max_length=200)
    deskripsi = models.TextField("deskripsi", blank=True)
    kategori = models.CharField("kategori", max_length=20, choices=Kategori.choices, default=Kategori.PERSIAPAN)
    bulan = models.DateField("bulan", help_text="Bulan pelaksanaan (tanggal 1).")
    tgl_tenggat = models.DateField("tenggat", null=True, blank=True)
    penanggung_jawab = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="tugas_humas", verbose_name="penanggung jawab",
    )
    status = models.CharField("status", max_length=10, choices=Status.choices, default=Status.BELUM)
    catatan = models.TextField("catatan", blank=True)
    bukti_file = models.FileField("bukti (berkas)", upload_to="rencana/bukti/%Y/%m/", blank=True)
    bukti_link = models.URLField("bukti (link)", blank=True)
    selesai_pada = models.DateTimeField("selesai pada", null=True, blank=True, editable=False)

    class Meta:
        verbose_name = "tugas"
        verbose_name_plural = "tugas"
        ordering = ["bulan", "tgl_tenggat", "pk"]

    def __str__(self):
        return self.judul

    def clean(self):
        if self.bulan and self.tgl_tenggat and self.tgl_tenggat < self.bulan.replace(day=1):
            raise ValidationError({"tgl_tenggat": "Tenggat tidak boleh sebelum bulan pelaksanaan."})

    def save(self, *args, **kwargs):
        if self.bulan:
            self.bulan = self.bulan.replace(day=1)
        if self.status == self.Status.SELESAI:
            self.selesai_pada = self.selesai_pada or timezone.now()
        else:
            self.selesai_pada = None
        super().save(*args, **kwargs)

    # ----- indikator tenggat

    @property
    def sisa_hari(self):
        if not self.tgl_tenggat:
            return None
        return (self.tgl_tenggat - timezone.localdate()).days

    @property
    def hari_terlambat(self):
        sisa = self.sisa_hari
        return -sisa if sisa is not None and sisa < 0 else 0

    @property
    def indikator(self):
        """'selesai' | 'terlambat' | 'mendekati' (≤ H-3) | 'normal'."""
        if self.status == self.Status.SELESAI:
            return "selesai"
        sisa = self.sisa_hari
        if sisa is None:
            return "normal"
        if sisa < 0:
            return "terlambat"
        if sisa <= HARI_PERINGATAN:
            return "mendekati"
        return "normal"

    @property
    def perlu_diingatkan(self):
        return self.indikator in ("terlambat", "mendekati")

    def pesan_pengingat(self):
        from apps.notifikasi.registry import pesan_pengingat_tugas

        return pesan_pengingat_tugas(self)

    @property
    def link_pengingat_wa(self):
        """Link wa.me ke penanggung jawab (kosong bila tidak ada nomor)."""
        if not self.penanggung_jawab_id:
            return ""
        profil = getattr(self.penanggung_jawab, "profil", None)
        nomor = profil.no_wa if profil else ""
        return link_wa(nomor, self.pesan_pengingat()) if nomor else ""
