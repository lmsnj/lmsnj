"""Tabel modul Rapor & Buku Induk (Tahap 1: pengaturan, buku induk, nilai, leger; Tahap 2: data wali kelas,
finalisasi, cetak, riwayat nilai; Tahap 3: PKL, kelulusan, kenaikan kelas).

Aturan modul:
- Semua tabel berawalan rpt_ dan punya kolom sekolah (`school`), supaya bisa dipakai banyak sekolah.
- Tabel lama (akun, kelas, mapel, asesmen) hanya dirujuk lewat foreign key di tabel ini; struktur tabel
  lama tidak diubah. Akun yang dihapus = rujukan dikosongkan (SET_NULL), agar data rapor tidak hilang dan
  penghapusan akun di fitur lama tetap berjalan seperti semula.
- Tidak ada nama sekolah, jabatan, NIUP, atau mapel yang ditulis di kode: semuanya data.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Exists, OuterRef, Q
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.academics.models import validate_academic_year
from apps.common.files import RandomUploadPath


class SchoolProfile(models.Model):
    """Isi sheet DATA UMUM: identitas sekolah yang dicetak di dokumen rapor (RPT-A01)."""

    school = models.OneToOneField(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_profile"
    )
    name = models.CharField("nama sekolah", max_length=150)
    npsn = models.CharField("NPSN", max_length=20, blank=True)
    address = models.CharField("alamat", max_length=255, blank=True)
    village = models.CharField("desa/kelurahan", max_length=100, blank=True)
    district = models.CharField("kecamatan", max_length=100, blank=True)
    regency = models.CharField("kabupaten/kota", max_length=100, blank=True)
    province = models.CharField("provinsi", max_length=100, blank=True)
    postal_code = models.CharField("kode pos", max_length=10, blank=True)
    phone = models.CharField("telepon", max_length=30, blank=True)
    website = models.CharField("website", max_length=150, blank=True)
    email = models.EmailField("email", blank=True)
    logo = models.FileField("logo", upload_to=RandomUploadPath("rapor"), blank=True)
    signing_city = models.CharField("kota tanda tangan", max_length=100, blank=True)
    # Tahap 2 (RPT-H06): batas nilai rapor dari hasil remedial; kosong = tanpa batas (nilai remedial apa adanya).
    remedial_max_score = models.PositiveSmallIntegerField(
        "batas nilai remedial", null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    # Tahap 3 (RPT-H07): kriteria kenaikan kelas; kosong = kriteria itu tidak dipakai.
    promotion_max_low_subjects = models.PositiveSmallIntegerField(
        "maks. mapel berpredikat terendah", null=True, blank=True
    )
    promotion_max_absent = models.PositiveSmallIntegerField(
        "maks. hari tanpa keterangan", null=True, blank=True
    )
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        db_table = "rpt_school_profile"
        verbose_name = "profil sekolah (rapor)"
        verbose_name_plural = "profil sekolah (rapor)"

    def __str__(self):
        return self.name


class Signatory(models.Model):
    """Penanda tangan berperiode (RPT-A02). Dokumen memakai pejabat yang menjabat pada tanggal
    dokumen, sehingga dokumen sejenis tidak pernah memuat NIUP berbeda."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_signatories"
    )
    position = models.CharField("jabatan", max_length=100, help_text="Contoh: Kepala Sekolah")
    name = models.CharField("nama", max_length=150)
    id_label = models.CharField("label nomor", max_length=20, blank=True, help_text="Contoh: NIP, NIUP")
    id_number = models.CharField("nomor pegawai", max_length=50, blank=True)
    starts_on = models.DateField("mulai menjabat")
    ends_on = models.DateField("selesai menjabat", null=True, blank=True)

    class Meta:
        db_table = "rpt_signatory"
        verbose_name = "penanda tangan"
        verbose_name_plural = "penanda tangan"
        ordering = ["position", "-starts_on"]

    def __str__(self):
        return f"{self.position}: {self.name}"


class Semester(models.IntegerChoices):
    ODD = 1, "Ganjil"
    EVEN = 2, "Genap"


class AcademicTerm(models.Model):
    """Tahun ajaran + semester (RPT-A03). Satu yang aktif per sekolah (dijaga di services)."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_terms"
    )
    academic_year = models.CharField("tahun ajaran", max_length=9, validators=[validate_academic_year])
    semester = models.PositiveSmallIntegerField("semester", choices=Semester.choices)
    report_date = models.DateField("tanggal rapor", null=True, blank=True)
    is_active = models.BooleanField("aktif", default=False)

    class Meta:
        db_table = "rpt_academic_year"
        verbose_name = "tahun ajaran & semester"
        verbose_name_plural = "tahun ajaran & semester"
        ordering = ["-academic_year", "-semester"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "academic_year", "semester"], name="rpt_unique_term_per_school"
            )
        ]

    def __str__(self):
        return f"{self.academic_year} {self.get_semester_display()}"

    @property
    def start_year(self):
        return int(self.academic_year[:4])


class Program(models.Model):
    """Program & konsentrasi keahlian (jurusan) (RPT-A04)."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_programs"
    )
    program_name = models.CharField("program keahlian", max_length=150)
    concentration = models.CharField("konsentrasi keahlian", max_length=150)
    code = models.CharField("singkatan", max_length=20)
    order = models.PositiveSmallIntegerField("urutan", default=0)

    class Meta:
        db_table = "rpt_program"
        verbose_name = "program keahlian"
        verbose_name_plural = "program keahlian"
        ordering = ["order", "code"]
        constraints = [models.UniqueConstraint(fields=["school", "code"], name="rpt_unique_program_code")]

    def __str__(self):
        return self.code


class StudentStatus(models.TextChoices):
    ACTIVE = "aktif", "Aktif"
    TRANSFER_IN = "mutasi_masuk", "Mutasi masuk"
    TRANSFER_OUT = "mutasi_keluar", "Mutasi keluar"
    GRADUATED = "lulus", "Lulus"
    DROPPED = "keluar", "Keluar"


# Siswa yang sudah meninggalkan sekolah (RPT-B04): tidak dimuat di semester sejak ia keluar.
LEFT_STATUSES = (StudentStatus.TRANSFER_OUT, StudentStatus.DROPPED)


class Gender(models.TextChoices):
    MALE = "L", "Laki-laki"
    FEMALE = "P", "Perempuan"


class Student(models.Model):
    """Buku induk: 24 kolom sheet DATA PESERTA DIDIK (RPT-B01). Satu siswa = satu baris, dipakai
    lintas semester. NISN & nomor induk unik per sekolah (jika diisi)."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.PROTECT, related_name="rpt_students"
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="akun siswa",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rpt_student",
    )
    # 24 kolom DATA PESERTA DIDIK (urutan sama dengan file Excel).
    full_name = models.CharField("nama lengkap", max_length=150)
    nis = models.CharField("nomor induk", max_length=30, blank=True)
    nisn = models.CharField("NISN", max_length=20, blank=True)
    birth_place = models.CharField("tempat lahir", max_length=100, blank=True)
    birth_date = models.DateField("tanggal lahir", null=True, blank=True)
    gender = models.CharField("jenis kelamin", max_length=1, choices=Gender.choices, blank=True)
    religion = models.CharField("agama", max_length=30, blank=True)
    family_status = models.CharField("status dalam keluarga", max_length=50, blank=True)
    child_order = models.PositiveSmallIntegerField("anak ke", null=True, blank=True)
    address = models.TextField("alamat peserta didik", blank=True)
    phone = models.CharField("nomor telepon", max_length=30, blank=True)
    previous_school = models.CharField("sekolah asal", max_length=150, blank=True)
    accepted_grade = models.CharField("diterima di kelas", max_length=30, blank=True)
    accepted_date = models.DateField("diterima pada tanggal", null=True, blank=True)
    father_name = models.CharField("nama ayah", max_length=150, blank=True)
    mother_name = models.CharField("nama ibu", max_length=150, blank=True)
    parent_address = models.TextField("alamat orang tua", blank=True)
    parent_phone = models.CharField("telepon orang tua", max_length=30, blank=True)
    father_job = models.CharField("pekerjaan ayah", max_length=100, blank=True)
    mother_job = models.CharField("pekerjaan ibu", max_length=100, blank=True)
    guardian_name = models.CharField("nama wali", max_length=150, blank=True)
    guardian_address = models.TextField("alamat wali", blank=True)
    guardian_phone = models.CharField("telepon wali", max_length=30, blank=True)
    guardian_job = models.CharField("pekerjaan wali", max_length=100, blank=True)
    # Di luar 24 kolom: tahun masuk dipakai menghitung semester ke-n (RPT-A03).
    entry_year = models.PositiveSmallIntegerField("tahun masuk (angkatan)", null=True, blank=True)
    status = models.CharField(
        "status", max_length=20, choices=StudentStatus.choices, default=StudentStatus.ACTIVE
    )
    # RPT-B04: hanya untuk mutasi keluar / keluar. Kosong = dianggap keluar hari ini (hilang dari semester berjalan,
    # semester yang sudah lewat tetap memuatnya). Aturannya di `grades.present_in`.
    left_date = models.DateField("tanggal keluar", null=True, blank=True)
    left_note = models.CharField("keterangan keluar", max_length=200, blank=True)
    # Pas foto 3x4 (RPT-B05): sudah dipotong 3:4 & dikompres JPEG (`photos.py`), hanya lewat endpoint `photo`.
    photo = models.FileField("pas foto", upload_to=RandomUploadPath("rapor/foto"), blank=True)
    created_at = models.DateTimeField("dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        db_table = "rpt_student"
        verbose_name = "siswa (buku induk)"
        verbose_name_plural = "siswa (buku induk)"
        ordering = ["full_name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["school", "nisn"], condition=~Q(nisn=""), name="rpt_unique_nisn"),
            models.UniqueConstraint(fields=["school", "nis"], condition=~Q(nis=""), name="rpt_unique_nis"),
        ]

    def __str__(self):
        return self.full_name


class ClassGroup(models.Model):
    """Rombel per tahun ajaran (RPT-A05). `classroom` (opsional) = kelas LMS asal nilai asesmen."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.PROTECT, related_name="rpt_class_groups"
    )
    academic_year = models.CharField("tahun ajaran", max_length=9, validators=[validate_academic_year])
    name = models.CharField("nama rombel", max_length=50)
    grade = models.CharField("tingkat", max_length=4)
    phase = models.CharField("fase", max_length=5, blank=True)
    program = models.ForeignKey(
        Program, verbose_name="program keahlian", on_delete=models.PROTECT, related_name="class_groups"
    )
    homeroom_teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="wali kelas",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rpt_homeroom_groups",
    )
    classroom = models.ForeignKey(
        "academics.Classroom",
        verbose_name="kelas LMS",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rpt_class_groups",
    )

    class Meta:
        db_table = "rpt_class_group"
        verbose_name = "rombel"
        verbose_name_plural = "rombel"
        ordering = ["-academic_year", "grade", "name"]
        constraints = [
            models.UniqueConstraint(fields=["school", "academic_year", "name"], name="rpt_unique_class_group")
        ]

    def __str__(self):
        return f"{self.name} ({self.academic_year})"


class ClassMember(models.Model):
    """Anggota rombel. Semua baris seorang siswa = riwayat rombelnya (pindah rombel = baris baru
    di rombel lain; satu rombel per tahun ajaran dijaga di services)."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_class_members"
    )
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel", on_delete=models.CASCADE, related_name="members"
    )
    student = models.ForeignKey(
        Student, verbose_name="siswa", on_delete=models.PROTECT, related_name="memberships"
    )
    number = models.PositiveSmallIntegerField("nomor urut", default=0)
    joined_at = models.DateTimeField("ditambahkan", auto_now_add=True)

    class Meta:
        db_table = "rpt_class_member"
        verbose_name = "anggota rombel"
        verbose_name_plural = "anggota rombel"
        ordering = ["number", "student__full_name"]
        constraints = [
            models.UniqueConstraint(fields=["class_group", "student"], name="rpt_unique_class_member")
        ]


class SubjectGroup(models.Model):
    """Kelompok mapel (Umum, Kejuruan, ...) dengan urutan tampil di rapor (RPT-A06)."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_subject_groups"
    )
    name = models.CharField("nama kelompok", max_length=100)
    order = models.PositiveSmallIntegerField("urutan", default=0)

    class Meta:
        db_table = "rpt_subject_group"
        verbose_name = "kelompok mapel"
        verbose_name_plural = "kelompok mapel"
        ordering = ["order", "id"]
        constraints = [models.UniqueConstraint(fields=["school", "name"], name="rpt_unique_subject_group")]

    def __str__(self):
        return self.name


class Curriculum(models.Model):
    """Struktur kurikulum: mapel per jurusan x semester ke-n (RPT-A07).

    `weights` = rumus nilai akhir dari asesmen LMS (RPT-C01), daftar komponen
    [{"label": "SAS", "title_contains": "SAS", "weight": 100}]; kosong = nilai diisi manual."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_curricula"
    )
    program = models.ForeignKey(
        Program, verbose_name="program keahlian", on_delete=models.PROTECT, related_name="curricula"
    )
    semester_number = models.PositiveSmallIntegerField(
        "semester ke", validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    subject = models.ForeignKey(
        "academics.Subject", verbose_name="mapel", on_delete=models.PROTECT, related_name="rpt_curricula"
    )
    subject_group = models.ForeignKey(
        SubjectGroup, verbose_name="kelompok mapel", on_delete=models.PROTECT, related_name="curricula"
    )
    leger_code = models.CharField("singkatan leger", max_length=20, blank=True)
    order = models.PositiveSmallIntegerField("urutan", default=0)
    # Struktur dipisah per tahun ajaran: perubahan tahun depan tidak boleh mengubah rapor yang sudah dibagikan.
    academic_year = models.CharField("tahun ajaran", max_length=9, blank=True, default="")
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="guru pengampu",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rpt_curricula",
    )
    weights = models.JSONField("bobot nilai", default=list, blank=True)

    class Meta:
        db_table = "rpt_curriculum"
        verbose_name = "struktur kurikulum"
        verbose_name_plural = "struktur kurikulum"
        ordering = ["program", "semester_number", "subject_group__order", "order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["program", "semester_number", "subject", "academic_year"],
                name="rpt_unique_curriculum_subject",
            )
        ]

    def __str__(self):
        return f"{self.program} smt {self.semester_number} {self.academic_year}: {self.subject}"


class Predicate(models.Model):
    """Rentang predikat (RPT-A08), mis. Sangat Baik 80-100. Deskripsi otomatis mengikuti rentang ini."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_predicates"
    )
    name = models.CharField("nama predikat", max_length=50)
    min_score = models.PositiveSmallIntegerField("nilai minimal", validators=[MaxValueValidator(100)])
    max_score = models.PositiveSmallIntegerField("nilai maksimal", validators=[MaxValueValidator(100)])

    class Meta:
        db_table = "rpt_predicate"
        verbose_name = "predikat"
        verbose_name_plural = "predikat"
        ordering = ["-min_score"]
        constraints = [models.UniqueConstraint(fields=["school", "name"], name="rpt_unique_predicate")]

    def __str__(self):
        return f"{self.name} ({self.min_score}-{self.max_score})"


class DescriptionBank(models.Model):
    """Isi sheet CAPAIAN SMT n (RPT-C04): kalimat capaian per mapel-kurikulum per predikat.
    `curriculum` kosong = deskripsi Kokurikuler jurusan itu di semester itu."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_descriptions"
    )
    program = models.ForeignKey(
        Program, verbose_name="program keahlian", on_delete=models.CASCADE, related_name="descriptions"
    )
    semester_number = models.PositiveSmallIntegerField("semester ke")
    curriculum = models.ForeignKey(
        Curriculum,
        verbose_name="mapel kurikulum",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="descriptions",
    )
    predicate = models.ForeignKey(
        Predicate, verbose_name="predikat", on_delete=models.CASCADE, related_name="descriptions"
    )
    # Mapel: selalu sama dengan tahun struktur kurikulumnya (diisi `save`); Kokurikuler: diisi sendiri.
    academic_year = models.CharField("tahun ajaran", max_length=9, blank=True, default="")
    text = models.TextField("deskripsi")

    class Meta:
        db_table = "rpt_description_bank"
        verbose_name = "bank deskripsi"
        verbose_name_plural = "bank deskripsi"
        ordering = ["program", "semester_number", "curriculum", "-predicate__min_score"]
        constraints = [
            models.UniqueConstraint(
                fields=["curriculum", "predicate"],
                condition=Q(curriculum__isnull=False),
                name="rpt_unique_description",
            ),
            models.UniqueConstraint(
                fields=["program", "semester_number", "predicate", "academic_year"],
                condition=Q(curriculum__isnull=True),
                name="rpt_unique_cocurricular_description",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.curriculum_id:
            self.academic_year = self.curriculum.academic_year
        super().save(*args, **kwargs)


class GradeSource(models.TextChoices):
    LMS = "lms", "Asesmen LMS"
    MANUAL = "manual", "Manual"
    IMPORT = "import", "Impor"
    FORM = "form", "Form Nilai Guru"
    PKL = "pkl", "Rata-rata PKL"


class OfficialSource(models.TextChoices):
    RULE = "rule", "Aturan konversi"
    MANUAL = "manual", "Diubah manual"


class ClassSubjectExclusion(models.Model):
    """Mapel struktur kurikulum yang tidak diikuti satu rombel di satu semester (RPT-A11). Tanpa baris = diikuti."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_subject_exclusions"
    )
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel", on_delete=models.CASCADE, related_name="subject_exclusions"
    )
    subject = models.ForeignKey(
        "academics.Subject", verbose_name="mapel", on_delete=models.CASCADE, related_name="rpt_exclusions"
    )
    semester = models.PositiveSmallIntegerField(
        "semester", validators=[MinValueValidator(1), MaxValueValidator(2)]
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="diatur oleh", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+",
    )  # fmt: skip
    created_at = models.DateTimeField("waktu", auto_now_add=True)

    class Meta:
        db_table = "rpt_class_subject_exclusion"
        verbose_name = "mapel yang tidak diikuti rombel"
        verbose_name_plural = "mapel yang tidak diikuti rombel"
        ordering = ["class_group", "semester", "subject__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["class_group", "subject", "semester"], name="rpt_unique_subject_exclusion"
            )
        ]

    def __str__(self):
        return f"{self.class_group} tanpa {self.subject}"


class ReportGradeQuerySet(models.QuerySet):
    def followed(self):
        """Tanpa nilai mapel yang sudah dikeluarkan dari rombelnya (RPT-A11)."""
        excluded = ClassSubjectExclusion.objects.filter(
            class_group=OuterRef("class_group"),
            subject=OuterRef("curriculum__subject"),
            semester=OuterRef("term__semester"),
        )
        return self.filter(~Exists(excluded))


class ReportGrade(models.Model):
    """Nilai akhir satu siswa di satu mapel pada satu semester (RPT-C01..C03).

    `lms_score` = hasil tarik terakhir dari asesmen (tetap disimpan walau ditimpa guru);
    `is_overridden` = nilai diubah manual sehingga tidak ditimpa saat tarik ulang;
    `description_edited` = deskripsi diketik guru sehingga tidak diganti otomatis."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_grades"
    )
    student = models.ForeignKey(
        Student, verbose_name="siswa", on_delete=models.PROTECT, related_name="grades"
    )
    curriculum = models.ForeignKey(
        Curriculum, verbose_name="mapel kurikulum", on_delete=models.PROTECT, related_name="grades"
    )
    term = models.ForeignKey(
        AcademicTerm, verbose_name="semester", on_delete=models.PROTECT, related_name="grades"
    )
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel", on_delete=models.PROTECT, related_name="grades"
    )
    score = models.PositiveSmallIntegerField(
        "nilai akhir", null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    lms_score = models.PositiveSmallIntegerField("nilai dari LMS", null=True, blank=True)
    source = models.CharField(
        "sumber", max_length=10, choices=GradeSource.choices, default=GradeSource.MANUAL
    )
    is_overridden = models.BooleanField("diubah manual", default=False)
    description = models.TextField("deskripsi capaian", blank=True)
    description_edited = models.BooleanField("deskripsi diedit", default=False)
    # RPT-I01: dua versi nilai. `score` di atas = NILAI MURNI (asli, dari LMS / guru; tidak pernah diubah aturan
    # konversi). Kolom berikut = NILAI RAPOR RESMI (untuk dinas), dihitung otomatis dari nilai murni lewat aturan
    # konversi (`conversion.py`) setiap kali nilai disimpan, kecuali diubah manual Waka Kurikulum / admin.
    official_score = models.PositiveSmallIntegerField(
        "nilai resmi", null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    official_source = models.CharField(
        "sumber nilai resmi", max_length=10, choices=OfficialSource.choices, default=OfficialSource.RULE
    )
    official_reason = models.CharField("alasan nilai resmi manual", max_length=255, blank=True)
    # nilai murni saat nilai resmi diubah manual; beda dengan `score` sekarang = nilai murninya berubah sesudahnya
    official_base_score = models.PositiveSmallIntegerField(
        "nilai murni saat diubah manual", null=True, blank=True
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="diubah oleh",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    updated_at = models.DateTimeField("diubah", auto_now=True)

    objects = ReportGradeQuerySet.as_manager()

    def save(self, *args, **kwargs):
        # Semua jalur yang menyimpan nilai (input guru, tarik LMS, PKL, impor) lewat sini, jadi nilai resmi selalu
        # mengikuti nilai murni terbaru. Impor di dalam fungsi agar tidak terjadi impor melingkar.
        from .conversion import refresh_official

        refresh_official(self)
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = {*kwargs["update_fields"], "official_score"}
        super().save(*args, **kwargs)

    @property
    def official_stale(self):
        """Nilai resmi manual yang nilai murninya sudah berubah sejak diubah (perlu ditinjau ulang)."""
        return self.official_source == OfficialSource.MANUAL and self.official_base_score != self.score

    class Meta:
        db_table = "rpt_grade"
        verbose_name = "nilai rapor"
        verbose_name_plural = "nilai rapor"
        ordering = ["student__full_name", "curriculum__order"]
        constraints = [
            models.UniqueConstraint(fields=["student", "curriculum", "term"], name="rpt_unique_grade")
        ]


class TeacherScore(models.Model):
    """Nilai akhir dari Form Nilai Guru, satu per guru (RPT-C09). Mapel yang diajar beberapa guru: nilai rapor
    (`ReportGrade.score`) = rata-rata baris ini, jadi guru yang belum mengisi tidak ikut dihitung."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_teacher_scores"
    )
    grade = models.ForeignKey(
        ReportGrade, verbose_name="nilai rapor", on_delete=models.CASCADE, related_name="teacher_scores"
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="guru", on_delete=models.CASCADE, related_name="+"
    )
    score = models.PositiveSmallIntegerField("nilai akhir", validators=[MaxValueValidator(100)])
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        db_table = "rpt_teacher_score"
        verbose_name = "nilai per guru"
        verbose_name_plural = "nilai per guru"
        ordering = ["teacher__full_name", "id"]
        constraints = [models.UniqueConstraint(fields=["grade", "teacher"], name="rpt_unique_teacher_score")]

    def __str__(self):
        return f"{self.grade} - {self.teacher}: {self.score}"


# --- Tahap 2: data wali kelas, finalisasi, cetak, riwayat nilai -----------------------------------------


class AttendanceSource(models.TextChoices):
    MANUAL = "manual", "Diisi manual"
    LMS = "lms", "Dari presensi LMS"


class SemesterRecord(models.Model):
    """Data wali kelas satu siswa pada satu semester (RPT-D01, D03, D04): kokurikuler, ketidakhadiran
    dalam hari, catatan wali kelas. Kosong (null) = belum diisi; dicetak "0 Hari"."""

    school = models.ForeignKey(
        "schools.School",
        verbose_name="sekolah",
        on_delete=models.CASCADE,
        related_name="rpt_semester_records",
    )
    student = models.ForeignKey(
        Student, verbose_name="siswa", on_delete=models.PROTECT, related_name="semester_records"
    )
    term = models.ForeignKey(
        AcademicTerm, verbose_name="semester", on_delete=models.PROTECT, related_name="semester_records"
    )
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel", on_delete=models.PROTECT, related_name="semester_records"
    )
    co_curricular = models.TextField("kokurikuler", blank=True)
    co_curricular_edited = models.BooleanField("kokurikuler diedit", default=False)
    sick = models.PositiveSmallIntegerField("sakit (hari)", null=True, blank=True)
    permit = models.PositiveSmallIntegerField("izin (hari)", null=True, blank=True)
    absent = models.PositiveSmallIntegerField("tanpa keterangan (hari)", null=True, blank=True)
    attendance_source = models.CharField(
        "sumber ketidakhadiran",
        max_length=10,
        choices=AttendanceSource.choices,
        default=AttendanceSource.MANUAL,
    )
    homeroom_note = models.TextField("catatan wali kelas", blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="diubah oleh",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        db_table = "rpt_semester_record"
        verbose_name = "data wali kelas"
        verbose_name_plural = "data wali kelas"
        ordering = ["student__full_name"]
        constraints = [models.UniqueConstraint(fields=["student", "term"], name="rpt_unique_semester_record")]

    def __str__(self):
        return f"{self.student} - {self.term}"


class Extracurricular(models.Model):
    """Daftar ekstrakurikuler sekolah (RPT-D02)."""

    school = models.ForeignKey(
        "schools.School",
        verbose_name="sekolah",
        on_delete=models.CASCADE,
        related_name="rpt_extracurriculars",
    )
    name = models.CharField("nama ekstrakurikuler", max_length=100)
    order = models.PositiveSmallIntegerField("urutan", default=0)
    is_active = models.BooleanField("aktif", default=True)

    class Meta:
        db_table = "rpt_extracurricular"
        verbose_name = "ekstrakurikuler"
        verbose_name_plural = "ekstrakurikuler"
        ordering = ["order", "name"]
        constraints = [models.UniqueConstraint(fields=["school", "name"], name="rpt_unique_extracurricular")]

    def __str__(self):
        return self.name


class StudentExtra(models.Model):
    """Ekstrakurikuler yang diikuti siswa pada satu semester: nilai + keterangan (boleh lebih dari satu)."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_student_extras"
    )
    student = models.ForeignKey(
        Student, verbose_name="siswa", on_delete=models.PROTECT, related_name="extras"
    )
    term = models.ForeignKey(
        AcademicTerm, verbose_name="semester", on_delete=models.PROTECT, related_name="student_extras"
    )
    extracurricular = models.ForeignKey(
        Extracurricular, verbose_name="ekstrakurikuler", on_delete=models.PROTECT, related_name="participants"
    )
    score = models.PositiveSmallIntegerField(
        "nilai", null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    description = models.TextField("keterangan", blank=True)
    order = models.PositiveSmallIntegerField("urutan", default=0)

    class Meta:
        db_table = "rpt_student_extra"
        verbose_name = "ekstrakurikuler siswa"
        verbose_name_plural = "ekstrakurikuler siswa"
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "term", "extracurricular"], name="rpt_unique_student_extra"
            )
        ]

    def __str__(self):
        return f"{self.student} - {self.extracurricular}"


class ReportState(models.TextChoices):
    DRAFT = "draft", "Draf"
    SUBMITTED = "submitted", "Diajukan wali kelas"
    FINAL = "final", "Final (divalidasi, terkunci)"


class ReportStatus(models.Model):
    """Alur finalisasi rapor satu rombel pada satu semester (RPT-G01). Tanpa baris = Draf.
    Final = nilai & data wali kelas terkunci; hanya admin yang bisa membuka kembali."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_report_statuses"
    )
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel", on_delete=models.PROTECT, related_name="report_statuses"
    )
    term = models.ForeignKey(
        AcademicTerm, verbose_name="semester", on_delete=models.PROTECT, related_name="report_statuses"
    )
    state = models.CharField("status", max_length=10, choices=ReportState.choices, default=ReportState.DRAFT)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="diajukan oleh", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    submitted_at = models.DateTimeField("diajukan", null=True, blank=True)
    validated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="divalidasi oleh", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    validated_at = models.DateTimeField("divalidasi", null=True, blank=True)
    confirmed_warnings = models.JSONField("peringatan yang dikonfirmasi", default=list, blank=True)
    return_note = models.TextField("catatan pengembalian", blank=True)
    # RPT-G04: rapor Final yang dirilis terlihat di akun siswa (menu Rapor Saya). Buka kunci = rilis ditarik.
    released_at = models.DateTimeField("dirilis ke siswa", null=True, blank=True)
    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="dirilis oleh", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        db_table = "rpt_report_status"
        verbose_name = "status rapor"
        verbose_name_plural = "status rapor"
        constraints = [
            models.UniqueConstraint(fields=["class_group", "term"], name="rpt_unique_report_status")
        ]

    def __str__(self):
        return f"{self.class_group} - {self.term}: {self.get_state_display()}"


class AuditLog(models.Model):
    """Catatan perubahan penting modul rapor (ajukan, kembalikan, validasi, buka kunci, konfirmasi peringatan,
    nilai diganti remedial). Hanya ditambah, tidak pernah diubah."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_audit_logs"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="pengguna", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    action = models.CharField("aksi", max_length=40)
    table = models.CharField("tabel", max_length=40, blank=True)
    record_id = models.PositiveIntegerField("id data", null=True, blank=True)
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    term = models.ForeignKey(
        AcademicTerm,
        verbose_name="semester",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    old_value = models.JSONField("nilai lama", null=True, blank=True)
    new_value = models.JSONField("nilai baru", null=True, blank=True)
    note = models.TextField("catatan", blank=True)
    created_at = models.DateTimeField("waktu", auto_now_add=True)

    class Meta:
        db_table = "rpt_audit_log"
        verbose_name = "log rapor"
        verbose_name_plural = "log rapor"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action}"


class PaperSize(models.TextChoices):
    A4 = "A4", "A4 (210 x 297 mm)"
    F4 = "F4", "F4 (215 x 330 mm)"


class PrintTemplate(models.Model):
    """Pengaturan cetak per jenis dokumen (RPT-G02): ukuran kertas, margin, dan teks tetap (judul, label)
    di `options` agar tidak ditulis di kode. Tanpa baris = bawaan sistem."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_print_templates"
    )
    document_type = models.CharField("jenis dokumen", max_length=30)
    paper_size = models.CharField(
        "ukuran kertas", max_length=5, choices=PaperSize.choices, default=PaperSize.A4
    )
    margin_top = models.PositiveSmallIntegerField("margin atas (mm)", default=15)
    margin_right = models.PositiveSmallIntegerField("margin kanan (mm)", default=15)
    margin_bottom = models.PositiveSmallIntegerField("margin bawah (mm)", default=15)
    margin_left = models.PositiveSmallIntegerField("margin kiri (mm)", default=20)
    options = models.JSONField("opsi & teks tetap", default=dict, blank=True)
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        db_table = "rpt_print_template"
        verbose_name = "template cetak"
        verbose_name_plural = "template cetak"
        constraints = [
            models.UniqueConstraint(fields=["school", "document_type"], name="rpt_unique_print_template")
        ]

    def __str__(self):
        return f"{self.document_type} ({self.paper_size})"


class GradeHistory(models.Model):
    """Riwayat nilai rapor yang diganti (RPT-H06: nilai remedial menggantikan nilai lama; nilai lama tetap
    tersimpan di sini)."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_grade_histories"
    )
    grade = models.ForeignKey(
        ReportGrade, verbose_name="nilai rapor", on_delete=models.CASCADE, related_name="history"
    )
    old_score = models.PositiveSmallIntegerField("nilai lama", null=True, blank=True)
    new_score = models.PositiveSmallIntegerField("nilai baru", null=True, blank=True)
    reason = models.CharField("alasan", max_length=20)
    note = models.CharField("catatan", max_length=255, blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="diubah oleh", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    changed_at = models.DateTimeField("waktu", auto_now_add=True)

    class Meta:
        db_table = "rpt_grade_history"
        verbose_name = "riwayat nilai rapor"
        verbose_name_plural = "riwayat nilai rapor"
        ordering = ["-changed_at", "-id"]

    def __str__(self):
        return f"{self.grade}: {self.old_score} -> {self.new_score}"


# --- Tahap 3: Praktik Kerja Lapangan (RPT-E01..E03) ---


class PklObjective(models.Model):
    """Tujuan pembelajaran (TP) PKL per program keahlian = isi sheet CAPAIAN PKL. Jumlah TP dinamis."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_pkl_objectives"
    )
    program = models.ForeignKey(
        Program, verbose_name="program keahlian", on_delete=models.CASCADE, related_name="pkl_objectives"
    )
    order = models.PositiveSmallIntegerField("urutan", default=0)
    statement = models.TextField("rumusan tujuan pembelajaran")

    class Meta:
        db_table = "rpt_pkl_objective"
        verbose_name = "tujuan pembelajaran PKL"
        verbose_name_plural = "tujuan pembelajaran PKL"
        ordering = ["program", "order", "id"]

    def __str__(self):
        return f"{self.program.code} TP{self.order}"


class PklDescription(models.Model):
    """Kalimat capaian satu TP PKL untuk satu predikat (deskripsi otomatis nilai TP)."""

    school = models.ForeignKey(
        "schools.School",
        verbose_name="sekolah",
        on_delete=models.CASCADE,
        related_name="rpt_pkl_descriptions",
    )
    objective = models.ForeignKey(
        PklObjective,
        verbose_name="tujuan pembelajaran",
        on_delete=models.CASCADE,
        related_name="descriptions",
    )
    predicate = models.ForeignKey(
        Predicate, verbose_name="predikat", on_delete=models.CASCADE, related_name="pkl_descriptions"
    )
    text = models.TextField("deskripsi")

    class Meta:
        db_table = "rpt_pkl_description"
        verbose_name = "deskripsi TP PKL"
        verbose_name_plural = "deskripsi TP PKL"
        constraints = [
            models.UniqueConstraint(fields=["objective", "predicate"], name="rpt_unique_pkl_description")
        ]

    def __str__(self):
        return f"{self.objective} - {self.predicate.name}"


class PklPlacement(models.Model):
    """Penempatan PKL satu siswa pada satu semester: tempat, tanggal, instruktur DUDI, guru pembimbing,
    ketidakhadiran (hari), catatan. Guru pembimbing tanpa akun cukup ditulis di `mentor_name`."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_pkl_placements"
    )
    student = models.ForeignKey(
        Student, verbose_name="siswa", on_delete=models.PROTECT, related_name="pkl_placements"
    )
    term = models.ForeignKey(
        AcademicTerm, verbose_name="semester", on_delete=models.PROTECT, related_name="pkl_placements"
    )
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="pkl_placements",
    )  # fmt: skip
    place = models.CharField("tempat PKL", max_length=150, blank=True)
    starts_on = models.DateField("tanggal mulai", null=True, blank=True)
    ends_on = models.DateField("tanggal selesai", null=True, blank=True)
    instructor = models.CharField("instruktur DUDI", max_length=150, blank=True)
    mentor = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="guru pembimbing", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="rpt_pkl_mentees",
    )  # fmt: skip
    mentor_name = models.CharField("nama guru pembimbing (tanpa akun)", max_length=150, blank=True)
    sick = models.PositiveSmallIntegerField("sakit (hari)", null=True, blank=True)
    permit = models.PositiveSmallIntegerField("izin (hari)", null=True, blank=True)
    absent = models.PositiveSmallIntegerField("tanpa keterangan (hari)", null=True, blank=True)
    note = models.TextField("catatan", blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="diubah oleh", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        db_table = "rpt_pkl_placement"
        verbose_name = "penempatan PKL"
        verbose_name_plural = "penempatan PKL"
        constraints = [models.UniqueConstraint(fields=["student", "term"], name="rpt_unique_pkl_placement")]

    def __str__(self):
        return f"{self.student} - {self.place}"


class PklGrade(models.Model):
    """Nilai satu TP PKL untuk satu penempatan; deskripsi otomatis dari predikat kecuali diedit."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_pkl_grades"
    )
    placement = models.ForeignKey(
        PklPlacement, verbose_name="penempatan", on_delete=models.CASCADE, related_name="grades"
    )
    objective = models.ForeignKey(
        PklObjective, verbose_name="tujuan pembelajaran", on_delete=models.PROTECT, related_name="grades"
    )
    score = models.PositiveSmallIntegerField(
        "nilai", null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    description = models.TextField("deskripsi capaian", blank=True)
    description_edited = models.BooleanField("deskripsi diedit", default=False)

    class Meta:
        db_table = "rpt_pkl_grade"
        verbose_name = "nilai TP PKL"
        verbose_name_plural = "nilai TP PKL"
        constraints = [
            models.UniqueConstraint(fields=["placement", "objective"], name="rpt_unique_pkl_grade")
        ]

    def __str__(self):
        return f"{self.placement} {self.objective}: {self.score}"


# --- Tahap 3: Kelulusan, transkrip, SKL (RPT-D05 kelulusan, F02..F04) ---


class GraduationStatus(models.TextChoices):
    PASSED = "lulus", "Lulus"
    FAILED = "tidak_lulus", "Tidak Lulus"


class Graduation(models.Model):
    """Data kelulusan satu siswa: status, tanggal lulus, tanggal dokumen (tanggal cetak transkrip & SKL), nomor ijazah,
    nomor transkrip, nomor SKL. Satu baris per siswa; nilai akhir TIDAK disimpan (dihitung dari nilai rapor semester
    agar selalu sama dengan leger)."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_graduations"
    )
    student = models.OneToOneField(
        Student, verbose_name="siswa", on_delete=models.PROTECT, related_name="graduation"
    )
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel tingkat akhir", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="graduations",
    )  # fmt: skip
    status = models.CharField("status kelulusan", max_length=15, choices=GraduationStatus.choices, blank=True)
    graduation_date = models.DateField("tanggal kelulusan", null=True, blank=True)
    issued_on = models.DateField("tanggal dokumen", null=True, blank=True)
    certificate_number = models.CharField("nomor ijazah", max_length=60, blank=True)
    transcript_number = models.CharField("nomor transkrip", max_length=60, blank=True)
    letter_number = models.CharField("nomor SKL", max_length=60, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="diubah oleh", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        db_table = "rpt_graduation"
        verbose_name = "kelulusan"
        verbose_name_plural = "kelulusan"
        ordering = ["student__full_name"]

    def __str__(self):
        return f"{self.student} - {self.get_status_display() or 'belum ditetapkan'}"


# --- Tahap 3: Kenaikan kelas & alumni (RPT-D05 kenaikan, H07..H09) ---


class PromotionStatus(models.TextChoices):
    PROMOTED = "naik", "Naik"
    HELD_BACK = "tidak_naik", "Tidak Naik"


class Promotion(models.Model):
    """Keputusan kenaikan satu siswa di akhir satu tahun ajaran (rombel bukan tingkat akhir; kelulusan tingkat akhir
    ada di `Graduation`). `target_group` = rombel di tahun ajaran berikutnya. Saran "ditinjau rapat" dari kriteria
    TIDAK disimpan: dihitung dari nilai & ketidakhadiran saat dibaca."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_promotions"
    )
    student = models.ForeignKey(
        Student, verbose_name="siswa", on_delete=models.PROTECT, related_name="promotions"
    )
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel", on_delete=models.PROTECT, related_name="promotions"
    )
    status = models.CharField("keputusan", max_length=15, choices=PromotionStatus.choices, blank=True)
    target_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel tujuan", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="incoming_promotions",
    )  # fmt: skip
    note = models.CharField("catatan rapat", max_length=255, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="diubah oleh", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        db_table = "rpt_promotion"
        verbose_name = "kenaikan kelas"
        verbose_name_plural = "kenaikan kelas"
        constraints = [
            models.UniqueConstraint(fields=["student", "class_group"], name="rpt_unique_promotion")
        ]

    def __str__(self):
        return f"{self.student} - {self.class_group}: {self.get_status_display() or 'belum'}"


# --- Tahap 4: dokumen terbit & verifikasi keaslian (RPT-G04, H10..H12) ---


class DocumentKind(models.TextChoices):
    REPORT = "rapor", "Rapor Semester"
    PKL = "rapor-pkl", "Rapor PKL"
    LEARNING_RESULT = "hasil-belajar", "Hasil Belajar"
    TRANSCRIPT = "transkrip-nilai", "Transkrip Nilai"
    SKL = "skl", "Surat Keterangan Lulus"


class DocumentIssue(models.Model):
    """Satu dokumen resmi yang pernah dicetak, dengan kode verifikasi unik (isi QR). Dibuat otomatis saat dicetak
    (`documents.py`); cetak ulang dengan isi sama = kode sama. Identitas yang tampil di halaman verifikasi DISALIN
    saat terbit (nama, NISN, penanda tangan), jadi tetap sama walau data siswa diubah kemudian. `revoked_at` terisi =
    tidak berlaku (dicabut, atau diterbitkan ulang -> `replaced_by`). Hanya ditambah; tidak pernah dihapus."""

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_documents"
    )
    student = models.ForeignKey(
        Student,
        verbose_name="siswa",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
    )
    kind = models.CharField("jenis dokumen", max_length=20, choices=DocumentKind.choices)
    term = models.ForeignKey(
        AcademicTerm,
        verbose_name="semester",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    code = models.CharField("kode verifikasi", max_length=16, unique=True)
    fingerprint = models.CharField("sidik isi", max_length=64)
    number = models.CharField("nomor dokumen", max_length=100, blank=True)
    student_name = models.CharField("nama siswa", max_length=150)
    nisn = models.CharField("NISN", max_length=20, blank=True)
    class_name = models.CharField("kelas", max_length=100, blank=True)
    period = models.CharField("periode", max_length=50, blank=True)
    place_date = models.CharField("tempat & tanggal dokumen", max_length=150, blank=True)
    signer_name = models.CharField("penanda tangan", max_length=150, blank=True)
    signer_position = models.CharField("jabatan penanda tangan", max_length=100, blank=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="dicetak oleh", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    issued_at = models.DateTimeField("terbit", auto_now_add=True)
    revoked_at = models.DateTimeField("tidak berlaku sejak", null=True, blank=True)
    revoked_reason = models.CharField("alasan tidak berlaku", max_length=255, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="dicabut oleh", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    replaced_by = models.ForeignKey(
        "self",
        verbose_name="diganti dengan",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        db_table = "rpt_document_issue"
        verbose_name = "dokumen terbit"
        verbose_name_plural = "dokumen terbit"
        ordering = ["-issued_at", "-id"]
        indexes = [models.Index(fields=["student", "kind", "term"], name="rpt_document_lookup")]

    def __str__(self):
        return f"{self.get_kind_display()} {self.student_name} ({self.code})"

    @property
    def is_valid(self):
        return self.revoked_at is None


# --- I. Dua versi nilai: aturan konversi nilai murni -> nilai rapor resmi (RPT-I01..I03) ---


class ConversionScope(models.TextChoices):
    SCHOOL = "school", "Sekolah"
    GRADE = "grade", "Jenjang (tingkat)"
    PROGRAM = "program", "Jurusan"
    SUBJECT = "subject", "Mapel"


class ConversionKind(models.TextChoices):
    SAME = "same", "Sama (resmi = murni)"
    MINIMUM = "min_threshold", "Batas minimal"
    SCALE = "scale", "Skala linear"
    ROUND = "round", "Pembulatan"


class ConversionRule(models.Model):
    """Satu langkah aturan konversi. Langkah-langkah dengan cakupan + sasaran + `effective_from` yang sama = satu
    rangkaian aturan yang dijalankan berurutan (`order`), mis. skala lalu pembulatan. Cakupan paling khusus yang
    cocok yang dipakai (mapel > jurusan > jenjang > sekolah), dan di cakupan itu rangkaian dengan `effective_from`
    terbaru yang tidak melewati akhir semester nilainya. Tanpa baris sama sekali = "sama" (bawaan sekolah baru).
    """

    school = models.ForeignKey(
        "schools.School",
        verbose_name="sekolah",
        on_delete=models.CASCADE,
        related_name="rpt_conversion_rules",
    )
    scope = models.CharField("cakupan", max_length=10, choices=ConversionScope.choices)
    grade = models.CharField("tingkat", max_length=4, blank=True)
    program = models.ForeignKey(
        Program, verbose_name="jurusan", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    subject = models.ForeignKey(
        "academics.Subject", verbose_name="mapel", on_delete=models.CASCADE, null=True, blank=True,
        related_name="rpt_conversion_rules",
    )  # fmt: skip
    effective_from = models.DateField("berlaku mulai")
    order = models.PositiveSmallIntegerField("urutan langkah", default=0)
    kind = models.CharField("jenis aturan", max_length=15, choices=ConversionKind.choices)
    params = models.JSONField("parameter", default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="dibuat oleh", on_delete=models.SET_NULL, null=True,
        blank=True, related_name="+",
    )  # fmt: skip
    created_at = models.DateTimeField("dibuat", auto_now_add=True)

    class Meta:
        db_table = "rpt_conversion_rule"
        verbose_name = "aturan konversi nilai"
        verbose_name_plural = "aturan konversi nilai"
        ordering = ["scope", "grade", "program", "subject", "-effective_from", "order", "id"]

    def __str__(self):
        return f"{self.get_scope_display()} {self.get_kind_display()} ({self.effective_from})"


# --- Tanda tangan & stempel digital (RPT-K01..K03) ---


class SignatureKind(models.TextChoices):
    SIGNATURE = "signature", "Tanda tangan"
    STAMP = "stamp", "Stempel sekolah"


class SignatureImage(models.Model):
    """Gambar tanda tangan (per nama pejabat, dicocokkan dengan nama yang tercetak di dokumen) atau stempel sekolah
    (satu per sekolah). Hanya dicetak di dokumen versi resmi; nonaktif = kembali ke tanda tangan basah."""

    school = models.ForeignKey(
        "schools.School",
        verbose_name="sekolah",
        on_delete=models.CASCADE,
        related_name="rpt_signature_images",
    )
    kind = models.CharField("jenis", max_length=10, choices=SignatureKind.choices)
    name = models.CharField(
        "nama penanda tangan",
        max_length=150,
        blank=True,
        help_text="Sama dengan nama di dokumen; kosong = stempel",
    )
    image = models.FileField("gambar", upload_to=RandomUploadPath("rapor"))
    is_active = models.BooleanField("dicetak", default=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="diunggah oleh", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="+",
    )  # fmt: skip
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        db_table = "rpt_signature_image"
        verbose_name = "tanda tangan / stempel"
        verbose_name_plural = "tanda tangan & stempel"
        ordering = ["kind", "name"]
        constraints = [
            models.UniqueConstraint(fields=["school", "kind", "name"], name="rpt_unique_signature_image")
        ]

    def __str__(self):
        return f"{self.get_kind_display()} {self.name}".strip()


@receiver(post_delete, sender=SignatureImage)
def delete_signature_file(sender, instance, **kwargs):
    # File ikut dihapus dari disk saat data dihapus (termasuk saat sekolah dihapus).
    if instance.image:
        instance.image.delete(save=False)


class ReportArchive(models.Model):
    """Data cetak rapor lama per rombel x semester, disalin dari file saat Impor Rapor Lama: tanggal rapor (kelas XII
    bisa berbeda dengan kelas X/XI di semester yang sama) dan wali kelas saat itu (belum tentu punya akun LMS).
    """

    school = models.ForeignKey(
        "schools.School", verbose_name="sekolah", on_delete=models.CASCADE, related_name="rpt_archives"
    )
    class_group = models.ForeignKey(
        ClassGroup, verbose_name="rombel", on_delete=models.CASCADE, related_name="archives"
    )
    term = models.ForeignKey(
        AcademicTerm, verbose_name="semester", on_delete=models.CASCADE, related_name="archives"
    )
    report_date = models.DateField("tanggal rapor", null=True, blank=True)
    homeroom_name = models.CharField("nama wali kelas", max_length=150, blank=True)
    homeroom_number = models.CharField("nomor pegawai wali kelas", max_length=50, blank=True)
    file_name = models.CharField("nama file asal", max_length=200, blank=True)

    class Meta:
        db_table = "rpt_report_archive"
        verbose_name = "arsip rapor lama"
        verbose_name_plural = "arsip rapor lama"
        constraints = [
            models.UniqueConstraint(fields=["class_group", "term"], name="rpt_unique_report_archive")
        ]

    def __str__(self):
        return f"{self.class_group} {self.term}"
