from django.conf import settings
from django.db import models

from apps.monitoring.models import Position

ALL_TEACHERS = "guru"
SCHOOL_ADMIN = "admin"
# Jabatan dari Akses Pimpinan (LeadershipAccess) + semua akun admin + semua guru.
POSITION_CHOICES = [(SCHOOL_ADMIN, "Admin"), *Position.choices, (ALL_TEACHERS, "Semua Guru")]


class AccessGrant(models.Model):
    """Fitur admin untuk satu jabatan ATAU satu akun (guru/admin) di satu sekolah. Hak akun = gabungan jabatan +
    akunnya. Tanpa baris = tidak ada fitur tambahan, KECUALI kolom Admin: tanpa baris = semua fitur."""

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="access_grants")
    position = models.CharField("jabatan", max_length=20, choices=POSITION_CHOICES, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="access_grants",
    )
    # Sama dengan admin sekolah, termasuk fitur yang ditambahkan ke aplikasi di kemudian hari.
    is_full = models.BooleanField("samakan dengan admin", default=False)
    modules = models.JSONField("fitur", default=list, blank=True)
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        verbose_name = "hak akses"
        verbose_name_plural = "hak akses"
        constraints = [
            models.UniqueConstraint(
                fields=["school", "user"],
                condition=models.Q(user__isnull=False),
                name="unique_access_per_user",
            ),
            models.UniqueConstraint(
                fields=["school", "position"],
                condition=models.Q(user__isnull=True),
                name="unique_access_per_position",
            ),
            models.CheckConstraint(
                condition=models.Q(user__isnull=True) ^ models.Q(position=""), name="access_position_or_user"
            ),
        ]

    def __str__(self):
        return f"{self.school}: {self.user or self.get_position_display()}"


class AccessChange(models.Model):
    """Riwayat perubahan hak akses (hanya ditambah). Nama disalin agar tetap terbaca bila akun dihapus."""

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="access_changes")
    target = models.CharField("penerima", max_length=200)
    description = models.TextField("hak akses baru")
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    changed_at = models.DateTimeField("waktu", auto_now_add=True)

    class Meta:
        verbose_name = "riwayat hak akses"
        verbose_name_plural = "riwayat hak akses"
        ordering = ["-changed_at", "-id"]

    def __str__(self):
        return f"{self.target}: {self.description}"
