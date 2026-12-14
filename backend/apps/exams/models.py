from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models

from apps.academics.models import validate_academic_year
from apps.payments.models import QUARTERS


class ExamEvent(models.Model):
    """Satu acara ujian sekolah (mis. "PAS Ganjil 2026/2027") beserta syarat kartu ujiannya.

    Batas syarat yang dikosongkan (null) = syarat itu tidak dipakai. Kelas yang ikut = kelas di
    tahun ajaran acara dengan tingkat di `grades` (kosong = semua tingkat).
    """

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.PROTECT, related_name="exam_events"
    )
    name = models.CharField("nama acara", max_length=100)
    academic_year = models.CharField("tahun ajaran", max_length=9, validators=[validate_academic_year])
    grades = models.JSONField("tingkat", default=list, blank=True)
    exam_start = models.DateField("tanggal mulai ujian")
    exam_end = models.DateField("tanggal selesai ujian", null=True, blank=True)
    # Rentang tanggal pertemuan & tenggat tugas yang dihitung untuk syarat. Kosong = sepanjang tahun ajaran.
    period_start = models.DateField("awal periode hitung", null=True, blank=True)
    period_end = models.DateField("akhir periode hitung", null=True, blank=True)

    min_attendance = models.PositiveSmallIntegerField(
        "min. kehadiran (%)", null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    count_excused = models.BooleanField("sakit & izin dihitung hadir", default=True)
    min_task_rate = models.PositiveSmallIntegerField(
        "min. tugas terkumpul (%)", null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    min_average = models.PositiveSmallIntegerField(
        "min. rata-rata nilai", null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    min_paid_quarter = models.PositiveSmallIntegerField(
        "min. lunas sampai triwulan", null=True, blank=True, validators=[MaxValueValidator(QUARTERS)]
    )
    require_homeroom_check = models.BooleanField("perlu persetujuan wali kelas", default=False)

    # Isi tambahan kartu ujian.
    card_note = models.TextField("catatan di kartu", blank=True)
    signer_title = models.CharField("jabatan penanda tangan", max_length=100, blank=True)
    signer_name = models.CharField("nama penanda tangan", max_length=100, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="dibuat oleh",
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    created_at = models.DateTimeField("dibuat", auto_now_add=True)

    class Meta:
        verbose_name = "acara ujian"
        verbose_name_plural = "acara ujian"
        ordering = ["-exam_start", "-id"]

    def __str__(self):
        return self.name


class ExamParticipant(models.Model):
    """Catatan per siswa di satu acara ujian: centang wali kelas, pengecualian (admin), dan ruang.

    Baris ini hanya ada jika ada yang diisi; siswa tanpa baris dinilai dari syarat otomatis saja.
    """

    event = models.ForeignKey(
        ExamEvent, verbose_name="acara ujian", on_delete=models.CASCADE, related_name="participants"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="siswa",
        on_delete=models.PROTECT,
        related_name="exam_participations",
    )
    homeroom_checked = models.BooleanField("disetujui wali kelas", default=False)
    exempted = models.BooleanField("dikecualikan", default=False)
    exemption_reason = models.CharField("alasan pengecualian", max_length=200, blank=True)
    room = models.CharField("ruang", max_length=50, blank=True)
    # Token di kartu peserta; dibuat saat kartu pertama kali dicetak. Dipakai untuk mulai mengerjakan
    # asesmen yang ditautkan ke acara ini (lihat services.verify_card).
    token = models.CharField("token kartu", max_length=8, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="diubah oleh",
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        verbose_name = "peserta ujian"
        verbose_name_plural = "peserta ujian"
        ordering = ["event", "student__full_name"]
        constraints = [
            models.UniqueConstraint(fields=["event", "student"], name="unique_participant_per_event")
        ]

    def __str__(self):
        return f"{self.student} - {self.event}"


class RequirementKind(models.TextChoices):
    CHECK = "check", "Centang (sudah/belum)"
    NUMBER = "number", "Angka dengan batas minimal"


class RequirementChecker(models.TextChoices):
    ADMIN = "admin", "Admin sekolah"
    HOMEROOM = "homeroom", "Wali kelas"
    USERS = "users", "Petugas tertentu"


class ExamRequirement(models.Model):
    """Syarat tambahan kartu ujian yang dibuat admin per acara (mis. "Lunas Kos Makan", "Kehadiran
    Pembinaan Al-Qur'an min. 90%"). Diisi per siswa oleh pemeriksa yang ditunjuk, bukan dihitung otomatis.

    Syarat otomatis (presensi, tugas, rata-rata, pembayaran) tetap berupa field di ExamEvent.
    """

    event = models.ForeignKey(
        ExamEvent, verbose_name="acara ujian", on_delete=models.CASCADE, related_name="requirements"
    )
    order = models.PositiveSmallIntegerField("urutan", default=0)
    label = models.CharField("nama syarat", max_length=150)
    description = models.CharField("keterangan", max_length=255, blank=True)
    kind = models.CharField(
        "jenis", max_length=10, choices=RequirementKind.choices, default=RequirementKind.CHECK
    )
    minimum = models.DecimalField("batas minimal", max_digits=7, decimal_places=2, null=True, blank=True)
    unit = models.CharField("satuan", max_length=10, blank=True)
    # Mis. lunas Kos Makan hanya untuk santri Wilayah Pusat: santri wilayah lain ditandai "Tidak berlaku".
    allow_not_applicable = models.BooleanField("boleh ditandai tidak berlaku", default=False)
    checker = models.CharField(
        "pemeriksa", max_length=10, choices=RequirementChecker.choices, default=RequirementChecker.ADMIN
    )
    checkers = models.ManyToManyField(
        settings.AUTH_USER_MODEL, verbose_name="petugas", blank=True, related_name="exam_requirements"
    )

    class Meta:
        verbose_name = "syarat tambahan ujian"
        verbose_name_plural = "syarat tambahan ujian"
        ordering = ["event", "order", "id"]

    def __str__(self):
        return self.label


class ExamRequirementResult(models.Model):
    """Isian satu syarat tambahan untuk satu siswa. Tanpa baris = belum diperiksa (belum memenuhi)."""

    requirement = models.ForeignKey(
        ExamRequirement, verbose_name="syarat", on_delete=models.CASCADE, related_name="results"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="siswa",
        on_delete=models.PROTECT,
        related_name="exam_requirement_results",
    )
    checked = models.BooleanField("terpenuhi", default=False)
    value = models.DecimalField("nilai", max_digits=7, decimal_places=2, null=True, blank=True)
    not_applicable = models.BooleanField("tidak berlaku", default=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="diisi oleh",
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        verbose_name = "isian syarat tambahan"
        verbose_name_plural = "isian syarat tambahan"
        constraints = [
            models.UniqueConstraint(fields=["requirement", "student"], name="unique_requirement_result")
        ]

    def __str__(self):
        return f"{self.requirement} - {self.student}"


class ExamCommittee(models.Model):
    """Panitia ujian sekolah: akun guru yang diberi tugas panitia (Jadwal Ujian, Rekap Soal Guru,
    Rekap Peserta Ujian, mengawasi semua asesmen). Akun tetap berperan guru; admin selalu panitia.
    Aturan aksesnya di committee.py."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="exam_committee"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="akun", on_delete=models.CASCADE, related_name="exam_committee"
    )
    note = models.CharField("tugas", max_length=100, blank=True)
    created_at = models.DateTimeField("dibuat", auto_now_add=True)

    class Meta:
        verbose_name = "panitia ujian"
        verbose_name_plural = "panitia ujian"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["school", "user"], name="unique_exam_committee_member")
        ]

    def __str__(self):
        return f"{self.user} - panitia {self.school}"
