from django.conf import settings
from django.db import models

from apps.core.models import BaseModel


class PerpanjanganLangganan(BaseModel):
    """Riwayat pembayaran/perpanjangan langganan sekolah (dicatat Super Admin CV)."""

    sekolah = models.ForeignKey("sekolah.Sekolah", on_delete=models.CASCADE, related_name="perpanjangan",
                                verbose_name="sekolah")
    mulai = models.DateField("mulai")
    berakhir = models.DateField("berakhir")
    jumlah_bulan = models.PositiveSmallIntegerField("lama (bulan)")
    nominal = models.PositiveIntegerField("nominal (Rp)", default=0)
    catatan = models.CharField("catatan", max_length=250, blank=True)
    dibuat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="+", verbose_name="dicatat oleh")

    class Meta:
        verbose_name = "perpanjangan langganan"
        verbose_name_plural = "perpanjangan langganan"
        ordering = ["-berakhir", "-created_at"]

    def __str__(self):
        return f"{self.sekolah} s.d. {self.berakhir}"
