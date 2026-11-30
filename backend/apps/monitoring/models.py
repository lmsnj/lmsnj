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


# --- Surat teguran (Tahap 8b) ---

DEFAULT_NUMBER_FORMAT = "{no}/ST/{bulan}/{tahun}"
DEFAULT_GREETING_OPEN = "Assalamu'alaikum War. Wab."
DEFAULT_GREETING_CLOSE = "Wassalamu'alaikum War. Wab."


class Letterhead(models.Model):
    """Kop surat resmi sekolah (pelengkap Identitas Sekolah: nama, slogan, logo tetap dari sana).
    Tanpa baris = kop hanya berisi nama, slogan, dan logo."""

    school = models.OneToOneField(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="letterhead"
    )
    foundation = models.CharField("nama yayasan / instansi induk", max_length=150, blank=True)
    official_name = models.CharField(
        "nama lengkap sekolah di kop",
        max_length=150,
        blank=True,
        help_text="Kosong = nama di Identitas Sekolah.",
    )
    tagline = models.CharField(
        "keterangan di kop", max_length=100, blank=True, help_text="Mis. Terakreditasi A."
    )
    region = models.CharField(
        "wilayah di kop", max_length=100, blank=True, help_text="Mis. Paiton Probolinggo."
    )
    address = models.CharField("alamat", max_length=255, blank=True)
    phone = models.CharField("telepon", max_length=50, blank=True)
    fax = models.CharField("fax", max_length=50, blank=True)
    email = models.EmailField("email", blank=True)
    website = models.CharField("website", max_length=100, blank=True)
    npsn = models.CharField("NPSN", max_length=20, blank=True)
    city = models.CharField("kota tempat surat", max_length=60, blank=True)
    number_format = models.CharField(
        "format nomor surat",
        max_length=80,
        default=DEFAULT_NUMBER_FORMAT,
        help_text="{no} = nomor urut per tahun (3 digit), {bulan} = bulan romawi, {tahun} = tahun, {kode} = kode sekolah.",
    )
    greeting_open = models.CharField(
        "salam pembuka", max_length=100, blank=True, default=DEFAULT_GREETING_OPEN
    )
    greeting_close = models.CharField(
        "salam penutup", max_length=100, blank=True, default=DEFAULT_GREETING_CLOSE
    )
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        verbose_name = "kop surat"
        verbose_name_plural = "kop surat"

    def __str__(self):
        return f"Kop surat {self.school}"


class TeacherContact(models.Model):
    """Nomor WhatsApp akun (tabel tambahan; tabel pengguna lama tidak diubah)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, verbose_name="akun", on_delete=models.CASCADE, related_name="contact"
    )
    whatsapp = models.CharField("nomor WhatsApp", max_length=20, blank=True)
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        verbose_name = "kontak guru"
        verbose_name_plural = "kontak guru"

    def __str__(self):
        return f"{self.user} {self.whatsapp}"


class LetterLevel(models.IntegerChoices):
    FIRST = 1, "Teguran I"
    SECOND = 2, "Teguran II"
    THIRD = 3, "Teguran III"


class LetterStatus(models.TextChoices):
    SENT = "sent", "Terkirim"
    CANCELLED = "cancelled", "Dibatalkan"


class WarningLetter(models.Model):
    """Surat teguran Kepala Sekolah kepada guru. Setelah diterbitkan isinya tidak bisa diubah
    (hanya dibatalkan dengan alasan); kop & penanda tangan disalin saat terbit agar surat lama
    tetap sama walau data sekolah berubah."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="warning_letters"
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="guru",
        on_delete=models.PROTECT,
        related_name="warning_letters",
    )
    year = models.PositiveSmallIntegerField("tahun")
    sequence = models.PositiveIntegerField("nomor urut")
    number = models.CharField("nomor surat", max_length=100)
    level = models.PositiveSmallIntegerField(
        "tingkat", choices=LetterLevel.choices, default=LetterLevel.FIRST
    )
    subject = models.CharField("perihal", max_length=200)
    body = models.TextField("isi surat")
    period_from = models.DateField("periode dari", null=True, blank=True)
    period_to = models.DateField("periode sampai", null=True, blank=True)
    snapshot = models.JSONField("data monitoring saat terbit", default=dict, blank=True)
    letterhead = models.JSONField("kop saat terbit", default=dict, blank=True)
    signer_name = models.CharField("nama penanda tangan", max_length=150)
    signer_nip = models.CharField("NIP penanda tangan", max_length=30, blank=True)
    signer_title = models.CharField("jabatan penanda tangan", max_length=60, default="Kepala Sekolah")
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="diterbitkan oleh",
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    issued_on = models.DateField("tanggal surat")
    created_at = models.DateTimeField("dibuat", auto_now_add=True)
    read_at = models.DateTimeField("dibaca guru", null=True, blank=True)
    whatsapp_sent_at = models.DateTimeField("dibagikan lewat WA", null=True, blank=True)
    status = models.CharField(
        "status", max_length=10, choices=LetterStatus.choices, default=LetterStatus.SENT
    )
    cancel_reason = models.CharField("alasan dibatalkan", max_length=200, blank=True)
    cancelled_at = models.DateTimeField("dibatalkan", null=True, blank=True)

    class Meta:
        verbose_name = "surat teguran"
        verbose_name_plural = "surat teguran"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "year", "sequence"], name="unique_letter_number_per_year"
            )
        ]

    def __str__(self):
        return f"{self.number} - {self.teacher}"
