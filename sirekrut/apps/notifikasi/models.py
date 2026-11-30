from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone

from apps.core.models import SekolahScopedModel

from .pesan_default import KODE_CHOICES


class TemplatePesan(SekolahScopedModel):
    kode = models.CharField("jenis pesan", max_length=40, choices=KODE_CHOICES)
    isi = models.TextField("isi pesan")

    class Meta:
        verbose_name = "template pesan"
        verbose_name_plural = "template pesan"
        ordering = ["kode"]
        constraints = [models.UniqueConstraint(fields=["sekolah", "kode"], name="template_unik_per_sekolah")]
        permissions = [("atur_wa", "Dapat mengatur WhatsApp sekolah (mode, gateway, template)")]

    def __str__(self):
        return self.get_kode_display()


class LogPesan(SekolahScopedModel):
    class Status(models.TextChoices):
        ANTRI = "antri", "Dalam antrian"
        TERKIRIM = "terkirim", "Terkirim"
        GAGAL = "gagal", "Gagal"
        LINK = "link", "Dibuka via wa.me"
        BATAL = "batal", "Dibatalkan"

    class Mode(models.TextChoices):
        LINK = "link", "Link wa.me"
        GATEWAY = "gateway", "Gateway"

    tujuan = models.CharField("nomor tujuan", max_length=20)
    isi = models.TextField("isi")
    kode = models.CharField("jenis pesan", max_length=40, blank=True)
    mode = models.CharField("mode", max_length=10, choices=Mode.choices)
    status = models.CharField("status", max_length=10, choices=Status.choices, db_index=True)
    dijadwalkan = models.DateTimeField("dijadwalkan", default=timezone.now, db_index=True)
    waktu_kirim = models.DateTimeField("waktu kirim", null=True, blank=True)
    percobaan = models.PositiveSmallIntegerField("percobaan", default=0)
    galat = models.CharField("keterangan galat", max_length=300, blank=True)
    dibuat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="+", verbose_name="dibuat oleh")
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveBigIntegerField(null=True, blank=True)
    terkait = GenericForeignKey("content_type", "object_id")

    class Meta:
        verbose_name = "log pesan"
        verbose_name_plural = "log pesan"
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["content_type", "object_id", "kode"])]

    def __str__(self):
        return f"{self.tujuan} · {self.get_status_display()}"
