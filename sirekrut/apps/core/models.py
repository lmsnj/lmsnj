"""
Model dasar yang diwarisi semua app.

- `BaseModel`: stempel waktu `created_at` & `updated_at`.
- `SekolahScopedModel`: data operasional milik satu sekolah (tenant).
  Wajib dipakai untuk semua data operasional agar isolasi tenant terjaga.
"""
from django.db import models


class BaseModel(models.Model):
    created_at = models.DateTimeField("dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("diperbarui", auto_now=True)

    class Meta:
        abstract = True


class SekolahQuerySet(models.QuerySet):
    def for_sekolah(self, sekolah):
        """Saring data hanya milik `sekolah` (objek Sekolah atau id)."""
        if sekolah is None:
            return self.none()
        return self.filter(sekolah=sekolah)


class SekolahManager(models.Manager.from_queryset(SekolahQuerySet)):
    pass


class SekolahScopedModel(BaseModel):
    sekolah = models.ForeignKey(
        "sekolah.Sekolah",
        on_delete=models.CASCADE,
        verbose_name="sekolah",
    )

    objects = SekolahManager()

    class Meta:
        abstract = True


class DataPeriodeMixin:
    """
    Untuk model yang punya FK `periode`: kolom `sekolah` selalu diturunkan
    dari `periode.sekolah` saat disimpan, sehingga tidak bisa salah tenant.
    """

    def save(self, *args, **kwargs):
        if self.periode_id:
            self.sekolah_id = self.periode.sekolah_id
        super().save(*args, **kwargs)
