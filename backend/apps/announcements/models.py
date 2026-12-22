from django.conf import settings
from django.db import models

from apps.academics.models import TeachingAssignment


class AnnouncementLevel(models.TextChoices):
    INFO = "info", "Info"
    IMPORTANT = "important", "Penting"
    WARNING = "warning", "Peringatan"


class Announcement(models.Model):
    """Pengumuman. teaching_assignment kosong = untuk seluruh sekolah `school` (hanya admin)."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="announcements"
    )
    title = models.CharField("judul", max_length=200)
    body = models.TextField("isi")
    # CASCADE: pengumuman bersifat ringan dan tidak boleh menghalangi penghapusan pengampu.
    teaching_assignment = models.ForeignKey(
        TeachingAssignment,
        verbose_name="kelas-mapel",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="announcements",
    )
    is_pinned = models.BooleanField("disematkan", default=False)
    level = models.CharField(
        "tingkat", max_length=10, choices=AnnouncementLevel.choices, default=AnnouncementLevel.INFO
    )
    # Muncul sebagai pop-up saat siswa membuka aplikasi, sampai ia menekan "Saya mengerti".
    show_popup = models.BooleanField("pop-up untuk siswa", default=True)
    popup_until = models.DateField("pop-up sampai tanggal", null=True, blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="penulis",
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    created_at = models.DateTimeField("dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        verbose_name = "pengumuman"
        verbose_name_plural = "pengumuman"
        ordering = ["-is_pinned", "-created_at"]

    def __str__(self):
        return self.title


class AnnouncementRead(models.Model):
    """Siswa sudah menekan "Saya mengerti" -> pop-up tidak muncul lagi untuknya."""

    announcement = models.ForeignKey(
        Announcement, verbose_name="pengumuman", on_delete=models.CASCADE, related_name="reads"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="pengguna", on_delete=models.CASCADE, related_name="+"
    )
    read_at = models.DateTimeField("dibaca", auto_now_add=True)

    class Meta:
        verbose_name = "pengumuman dibaca"
        verbose_name_plural = "pengumuman dibaca"
        constraints = [
            models.UniqueConstraint(fields=["announcement", "user"], name="unique_announcement_read")
        ]

    def __str__(self):
        return f"{self.user} - {self.announcement}"
