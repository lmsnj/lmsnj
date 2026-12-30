from django.db import models

from apps.common.appearance import DEFAULT_FONT, DEFAULT_STYLE, FONT_CHOICES, STYLE_CHOICES
from apps.common.files import RandomUploadPath

# Identitas yayasan/aplikasi (tampil di halaman login). Identitas tiap sekolah ada di apps/schools.
DEFAULT_SCHOOL_NAME = "Sigma Teknologi"
DEFAULT_SLOGAN = ""
DEFAULT_APP_NAME = "LMS Sigma"


class SiteSettings(models.Model):
    """Pengaturan identitas sekolah. Hanya ada SATU baris (pk=1), ambil lewat `SiteSettings.load()`."""

    school_name = models.CharField("nama sekolah", max_length=100, default=DEFAULT_SCHOOL_NAME)
    slogan = models.CharField("slogan", max_length=150, blank=True, default=DEFAULT_SLOGAN)
    app_name = models.CharField("nama aplikasi", max_length=100, default=DEFAULT_APP_NAME)
    # Kosong = memakai logo bawaan (placeholder) di frontend.
    logo = models.FileField("logo", upload_to=RandomUploadPath("branding"), blank=True)
    # Tampilan mode Super Admin (tanpa sekolah terbuka); tiap sekolah punya pengaturannya sendiri.
    style = models.CharField("gaya tampilan", max_length=20, choices=STYLE_CHOICES, default=DEFAULT_STYLE)
    font = models.CharField("huruf tampilan", max_length=20, choices=FONT_CHOICES, default=DEFAULT_FONT)
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        verbose_name = "identitas sekolah"
        verbose_name_plural = "identitas sekolah"

    def __str__(self):
        return self.school_name

    def save(self, *args, **kwargs):
        self.pk = 1  # selalu satu baris saja
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        settings, _ = cls.objects.get_or_create(pk=1)
        return settings
