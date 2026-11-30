from django.conf import settings
from django.db import models
from django.utils import timezone


class Position(models.TextChoices):
    # Nilai sama dengan pilihan pengaturan monitoring.jabatan_akses (registry.py).
    HEADMASTER = "kepala_sekolah", "Kepala Sekolah"
    CURRICULUM = "waka_kurikulum", "Waka Kurikulum"
    STUDENT_AFFAIRS = "waka_kesiswaan", "Waka Kesiswaan"
    OTHER = "lainnya", "Jabatan lainnya"


class LeadershipAccess(models.Model):
    """Jabatan pimpinan yang ditempelkan ke akun yang sudah ada (biasanya akun guru).

    Akun tetap berperan guru/admin seperti biasa; jabatan hanya menambah akses ke Monitoring.
    Jabatan mana yang boleh membuka diatur di pengaturan monitoring.jabatan_akses.
    """

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="leadership_access"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="akun",
        on_delete=models.CASCADE,
        related_name="leadership_access",
    )
    position = models.CharField("jabatan", max_length=20, choices=Position.choices)
    note = models.CharField("keterangan", max_length=100, blank=True)
    is_active = models.BooleanField("aktif", default=True)
    created_at = models.DateTimeField("dibuat", auto_now_add=True)

    class Meta:
        verbose_name = "akses pimpinan"
        verbose_name_plural = "akses pimpinan"
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["school", "user"], name="unique_leadership_access_per_school")
        ]

    def __str__(self):
        return f"{self.user} - {self.get_position_display()}"


class ActivityAction(models.TextChoices):
    # Hanya aktivitas yang TIDAK tercatat di tabel lain. Membuat materi/tugas, mengisi presensi,
    # menilai tugas, dll. dibaca langsung dari tabelnya (lihat services.event_sources).
    LOGIN = "login", "Masuk ke LMS"
    OPEN_MATERIAL = "buka_materi", "Membuka materi"
    PRESENTATION = "presentasi", "Mode presentasi"
    DIRECT_GRADING = "penilaian_langsung", "Mengisi penilaian langsung"
    QR_QUIZ = "kuis_qr", "Menjalankan Kuis QR"
    LKPD_PHOTO = "foto_lkpd", "Unggah foto LKPD"


class ActivityLog(models.Model):
    """Satu catatan aktivitas guru/siswa. Hanya ditulis (lapisan tambahan), tidak pernah dibaca
    endpoint lama. Data lain (materi, tugas, presensi, nilai) dibaca langsung dari tabelnya."""

    school = models.ForeignKey(
        "schools.School",
        verbose_name="sekolah",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="akun", on_delete=models.CASCADE, related_name="activity_logs"
    )
    role = models.CharField("peran", max_length=20)
    action = models.CharField("aksi", max_length=30, choices=ActivityAction.choices)
    object_type = models.CharField("jenis objek", max_length=30, blank=True)
    object_id = models.PositiveIntegerField("id objek", null=True, blank=True)
    classroom = models.ForeignKey(
        "academics.Classroom",
        verbose_name="kelas",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    subject = models.ForeignKey(
        "academics.Subject",
        verbose_name="mapel",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField("waktu", default=timezone.now, db_index=True)

    class Meta:
        verbose_name = "log aktivitas"
        verbose_name_plural = "log aktivitas"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "created_at"], name="activity_user_time")]

    def __str__(self):
        return f"{self.user} {self.get_action_display()} {self.created_at:%Y-%m-%d %H:%M}"
