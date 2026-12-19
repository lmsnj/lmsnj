from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from apps.academics.models import TeachingAssignment
from apps.common.files import RandomUploadPath, delete_file


class Assessment(models.Model):
    """Lembar asesmen (kuis online): pilihan ganda, PG kompleks, dan kategori (dinilai otomatis),
    serta esai (dinilai guru)."""

    teaching_assignment = models.ForeignKey(
        TeachingAssignment, verbose_name="kelas-mapel", on_delete=models.PROTECT, related_name="assessments"
    )
    title = models.CharField("judul", max_length=200)
    instructions = models.TextField("petunjuk", blank=True)
    # Kosong = langsung bisa dikerjakan begitu terbit. Diisi = siswa baru bisa MULAI sejak waktu ini
    # (jadwal ujian); diatur guru di form atau panitia (admin) lewat Jadwal Ujian sekaligus banyak.
    opens_at = models.DateTimeField("dibuka mulai", null=True, blank=True)
    due_at = models.DateTimeField("tenggat")
    # Diisi saat panitia (admin) mengatur jadwal lewat Jadwal Ujian: jam dibuka, tenggat, dan durasi
    # terkunci bagi guru (hanya tampil) sampai panitia menyerahkannya kembali (kosong lagi).
    scheduled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="dijadwalkan panitia",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    # Kosong = tanpa batas waktu (siswa bisa mengerjakan sampai tenggat).
    duration_minutes = models.PositiveSmallIntegerField(
        "durasi (menit)", null=True, blank=True, validators=[MinValueValidator(5), MaxValueValidator(300)]
    )
    show_answers = models.BooleanField("tampilkan kunci jawaban setelah tenggat", default=True)
    # Pengawasan: keluar dari halaman ujian (pindah tab/aplikasi, keluar layar penuh) selalu dicatat.
    # max_violations > 0 = jawaban otomatis dikumpulkan setelah keluar sebanyak itu.
    max_violations = models.PositiveSmallIntegerField(
        "batas keluar halaman", default=0, validators=[MaxValueValidator(20)]
    )
    require_fullscreen = models.BooleanField("wajib layar penuh (laptop/PC)", default=False)
    # KKM dalam skala 100 (nilai / nilai maksimal x 100). Kosong = tanpa KKM (tanpa status tuntas/remedial).
    passing_score = models.PositiveSmallIntegerField(
        "KKM", null=True, blank=True, validators=[MaxValueValidator(100)]
    )
    # Siswa di bawah KKM boleh mengerjakan ulang soal yang sama sebanyak ini (0 = tanpa remedial).
    remedial_attempts = models.PositiveSmallIntegerField(
        "kesempatan remedial", default=0, validators=[MaxValueValidator(3)]
    )
    # Kosong = remedial harus selesai sebelum tenggat utama.
    remedial_due_at = models.DateTimeField("tenggat remedial", null=True, blank=True)
    # Kosong = remedial boleh langsung setelah nilai keluar. Diisi = remedial punya jadwal sendiri
    # (mis. hari remedial sekolah), siswa di bawah KKM baru bisa memulai remedial sejak waktu ini.
    remedial_opens_at = models.DateTimeField("remedial dibuka mulai", null=True, blank=True)
    # Diisi = siswa wajib memenuhi syarat kartu ujian acara ini dan memasukkan token kartunya saat mulai.
    exam_event = models.ForeignKey(
        "exams.ExamEvent",
        verbose_name="acara ujian (syarat kartu)",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assessments",
    )
    # Ujian di lab: urutan soal / pilihan PG berbeda tiap siswa (lihat shuffle.py). Jawaban tetap nomor asli.
    shuffle_questions = models.BooleanField("acak urutan soal", default=False)
    shuffle_choices = models.BooleanField("acak urutan pilihan PG", default=False)
    # Pengerjaan terikat ke perangkat (browser) tempat siswa mulai; pindah perangkat lewat pengawas.
    lock_device = models.BooleanField("kunci satu perangkat", default=False)
    # Guru pengawas (boleh guru mana pun di sekolah itu): hanya membuka panel pengawas, tidak bisa
    # mengubah soal/nilai. Guru tim & admin selalu boleh mengawasi. Lihat proctoring.py.
    proctors = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="proctored_assessments", verbose_name="pengawas"
    )
    is_published = models.BooleanField("terbit", default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="dibuat oleh",
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )
    created_at = models.DateTimeField("dibuat", auto_now_add=True)
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        verbose_name = "lembar asesmen"
        verbose_name_plural = "lembar asesmen"
        ordering = ["-due_at"]

    def __str__(self):
        return self.title

    @property
    def is_past_due(self):
        return timezone.now() > self.due_at

    @property
    def is_open(self):
        """Sudah melewati jam buka (dihitung di server, bukan jam HP siswa)."""
        return self.opens_at is None or timezone.now() >= self.opens_at

    @property
    def remedial_is_open(self):
        return self.remedial_opens_at is None or timezone.now() >= self.remedial_opens_at

    @property
    def last_due_at(self):
        """Batas terakhir mengerjakan (termasuk remedial). Kunci jawaban baru dibuka setelah ini."""
        if self.remedial_attempts and self.remedial_due_at and self.remedial_due_at > self.due_at:
            return self.remedial_due_at
        return self.due_at


class QuestionKind(models.TextChoices):
    CHOICE = "choice", "Pilihan ganda"
    # PG kompleks MCMA: jawaban benar lebih dari satu.
    MULTIPLE = "multiple", "PG kompleks"
    # PG kompleks kategori: setiap pernyataan dijawab Benar/Salah (label bisa diganti guru).
    CATEGORY = "category", "Kategori (Benar/Salah)"
    ESSAY = "essay", "Esai"
    # Soal interaktif (lihat interactive.py): isi soal di `content`, kunci di `answer_key`.
    FILL_BLANK = "fill_blank", "Isian singkat"
    DRAG_DROP = "drag_drop", "Tarik & lepas"
    MATCHING = "matching", "Menjodohkan"
    INTERACTIVE_VIDEO = "interactive_video", "Video interaktif"


# Jenis soal yang dinilai otomatis dengan kunci jawaban.
AUTO_GRADED_KINDS = (QuestionKind.CHOICE, QuestionKind.MULTIPLE, QuestionKind.CATEGORY)
INTERACTIVE_KINDS = (
    QuestionKind.FILL_BLANK,
    QuestionKind.DRAG_DROP,
    QuestionKind.MATCHING,
    QuestionKind.INTERACTIVE_VIDEO,
)


class ScoringMode(models.TextChoices):
    # Poin dibagi rata per celah/pasangan yang benar.
    PARTIAL = "partial", "Sebagian (per celah/pasangan benar)"
    ALL_OR_NOTHING = "all_or_nothing", "Semua benar atau 0"


class TextDirection(models.TextChoices):
    AUTO = "auto", "Otomatis"
    RTL = "rtl", "Kanan ke kiri (Arab)"
    LTR = "ltr", "Kiri ke kanan"


class Question(models.Model):
    """Soal. Teks (stimulus, pertanyaan, pilihan) boleh berisi rumus LaTeX di antara $...$ atau
    $$...$$ dan teks Arab berharakat; disimpan apa adanya (tidak dinormalisasi) agar tidak rusak."""

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="questions")
    order = models.PositiveIntegerField("urutan", default=0)
    kind = models.CharField("jenis", max_length=20, choices=QuestionKind.choices, default=QuestionKind.CHOICE)
    # Bacaan/konteks sebelum pertanyaan (opsional), mis. teks bacaan, tabel, atau keterangan grafik.
    stimulus = models.TextField("stimulus", blank=True)
    # Soal grup: soal dengan kode grup yang sama memakai stimulus bersama, yaitu stimulus soal
    # pertama di grup itu (soal lain di grup boleh tanpa stimulus).
    group = models.CharField("grup stimulus", max_length=30, blank=True)
    text = models.TextField("pertanyaan")
    text_direction = models.CharField(
        "arah teks", max_length=4, choices=TextDirection.choices, default=TextDirection.AUTO
    )
    points = models.PositiveSmallIntegerField(
        "poin", default=1, validators=[MinValueValidator(1), MaxValueValidator(100)]
    )
    # Pilihan ganda & PG kompleks: daftar teks pilihan. Kategori: daftar pernyataan.
    choices = models.JSONField("pilihan", default=list, blank=True)
    # Pilihan ganda: indeks (mulai 0) jawaban yang benar.
    correct_choice = models.PositiveSmallIntegerField("jawaban benar", null=True, blank=True)
    # PG kompleks: indeks semua pilihan yang benar, mis. [0, 2].
    # Kategori: untuk setiap pernyataan, indeks label yang benar (0 = label pertama), mis. [0, 1, 0].
    correct_choices = models.JSONField("jawaban benar (PG kompleks/kategori)", default=list, blank=True)
    # Kategori: dua label jawaban, mis. ["Benar", "Salah"] atau ["Sesuai", "Tidak sesuai"].
    category_labels = models.JSONField("label kategori", default=list, blank=True)
    # Soal interaktif: `content` = isi soal yang boleh dilihat siswa (tanpa jawaban), `answer_key` =
    # kunci + rancangan asli guru ("spec"). answer_key TIDAK PERNAH dikirim ke siswa saat mengerjakan.
    content = models.JSONField("isi soal interaktif", default=dict, blank=True)
    answer_key = models.JSONField("kunci soal interaktif", default=dict, blank=True)
    scoring_mode = models.CharField(
        "mode skor", max_length=15, choices=ScoringMode.choices, default=ScoringMode.PARTIAL
    )

    class Meta:
        verbose_name = "soal"
        verbose_name_plural = "soal"
        ordering = ["order", "id"]

    def __str__(self):
        return self.text[:50]

    @property
    def has_answer_key(self):
        if self.kind == QuestionKind.CHOICE:
            return self.correct_choice is not None
        if self.kind == QuestionKind.MULTIPLE:
            return bool(self.correct_choices)
        if self.kind == QuestionKind.CATEGORY:
            return bool(self.choices) and len(self.correct_choices) == len(self.choices)
        if self.kind == QuestionKind.INTERACTIVE_VIDEO and self.content.get("source") == "file":
            # Video unggahan: soal baru lengkap setelah file videonya diunggah.
            return bool(self.answer_key) and self.images.filter(slot=ImageSlot.VIDEO).exists()
        if self.kind in INTERACTIVE_KINDS:
            return bool(self.answer_key)
        return True


class Attempt(models.Model):
    """Satu pengerjaan siswa. `number` 1 = pengerjaan utama, 2 dst. = remedial (lihat results.py)."""

    assessment = models.ForeignKey(Assessment, on_delete=models.PROTECT, related_name="attempts")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="attempts")
    number = models.PositiveSmallIntegerField("percobaan ke", default=1)
    started_at = models.DateTimeField("mulai", auto_now_add=True)
    submitted_at = models.DateTimeField("dikumpulkan", null=True, blank=True)
    is_late = models.BooleanField("terlambat", default=False)
    # Terisi setelah SEMUA jawaban (termasuk esai) sudah dinilai.
    score = models.DecimalField("nilai", max_digits=7, decimal_places=2, null=True, blank=True)
    # Jawaban sementara yang disimpan otomatis selama mengerjakan (dipakai saat dikumpulkan otomatis).
    draft_answers = models.JSONField("jawaban sementara", default=list, blank=True)
    violation_count = models.PositiveSmallIntegerField("jumlah keluar halaman", default=0)
    auto_submitted = models.BooleanField("dikumpulkan otomatis", default=False)
    # Video interaktif mode latihan: jawaban checkpoint yang sudah diperiksa server (sudah melihat
    # benar/salah) dikunci di sini agar tidak bisa diganti. {question_id: {checkpoint_id: jawaban}}
    checkpoint_answers = models.JSONField("jawaban checkpoint terkunci", default=dict, blank=True)
    # Tambahan waktu dari pengawas (menit), di atas durasi/tenggat. Lihat proctoring.py.
    extra_minutes = models.PositiveIntegerField("tambahan waktu (menit)", default=0)
    # Terakhir perangkat siswa menghubungi server (simpan jawaban sementara), untuk panel pengawas.
    last_seen_at = models.DateTimeField("terakhir aktif", null=True, blank=True)
    # Kunci satu perangkat: kode acak dari browser siswa (kosong = terikat ke perangkat berikutnya).
    device_id = models.CharField("kode perangkat", max_length=64, blank=True)
    # Terakhir kali perangkat LAIN mencoba membuka pengerjaan ini (ditolak), untuk pengawas.
    other_device_at = models.DateTimeField("dicoba dari perangkat lain", null=True, blank=True)

    class Meta:
        verbose_name = "pengerjaan"
        verbose_name_plural = "pengerjaan"
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(fields=["assessment", "student", "number"], name="unique_attempt_number")
        ]

    def __str__(self):
        return f"{self.assessment} - {self.student}"

    @property
    def deadline(self):
        """Batas waktu mengerjakan: mulai + durasi, tetapi tidak melewati tenggat (remedial: tenggat remedial)."""
        due = self.assessment.due_at if self.number == 1 else self.assessment.last_due_at
        if self.assessment.duration_minutes:
            due = min(self.started_at + timedelta(minutes=self.assessment.duration_minutes), due)
        # Tambahan waktu pengawas boleh melewati tenggat (mis. listrik lab padam).
        return due + timedelta(minutes=self.extra_minutes)


class Answer(models.Model):
    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="answers")
    choice = models.PositiveSmallIntegerField("pilihan", null=True, blank=True)
    # PG kompleks: indeks pilihan yang dicentang. Kategori: indeks label per pernyataan (None = kosong).
    choices = models.JSONField("pilihan (PG kompleks/kategori)", default=list, blank=True)
    text = models.TextField("jawaban", blank=True)
    # Soal interaktif: jawaban per celah/pasangan/checkpoint (bentuknya lihat interactive.py).
    response = models.JSONField("jawaban soal interaktif", default=dict, blank=True)
    # Kosong = belum dinilai (hanya terjadi pada esai yang diisi siswa).
    points = models.DecimalField("poin", max_digits=6, decimal_places=2, null=True, blank=True)
    feedback = models.TextField("umpan balik", blank=True)

    class Meta:
        verbose_name = "jawaban"
        verbose_name_plural = "jawaban"
        ordering = ["question__order", "question_id"]
        constraints = [
            models.UniqueConstraint(fields=["attempt", "question"], name="unique_answer_per_question")
        ]


class ViolationKind(models.TextChoices):
    HIDDEN = "hidden", "Pindah tab / aplikasi"
    BLUR = "blur", "Membuka jendela lain"
    FULLSCREEN_EXIT = "fullscreen_exit", "Keluar dari layar penuh"
    NAVIGATE = "navigate", "Meninggalkan halaman ujian"


class ProctorAction(models.Model):
    """Catatan tindakan pengawas (tambah waktu, buka kembali, ulang dari awal) agar bisa ditelusuri.
    Menyimpan asesmen & siswa langsung karena "ulang dari awal" menghapus pengerjaannya."""

    class Kind(models.TextChoices):
        ADD_TIME = "add_time", "Tambah waktu"
        REOPEN = "reopen", "Buka kembali"
        RESET = "reset", "Ulang dari awal"
        UNLOCK = "unlock", "Pindah perangkat"

    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="proctor_actions")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    kind = models.CharField("tindakan", max_length=10, choices=Kind.choices)
    minutes = models.PositiveIntegerField("menit", default=0)
    created_at = models.DateTimeField("waktu", auto_now_add=True)

    class Meta:
        verbose_name = "tindakan pengawas"
        verbose_name_plural = "tindakan pengawas"
        ordering = ["-created_at"]


class AttemptEvent(models.Model):
    """Catatan setiap kali siswa keluar dari halaman ujian, untuk ditinjau guru."""

    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name="events")
    kind = models.CharField("jenis", max_length=20, choices=ViolationKind.choices)
    created_at = models.DateTimeField("waktu", auto_now_add=True)

    class Meta:
        verbose_name = "catatan pengawasan"
        verbose_name_plural = "catatan pengawasan"
        ordering = ["created_at"]


class ImageSlot(models.TextChoices):
    STIMULUS = "stimulus", "Gambar stimulus"
    QUESTION = "question", "Gambar soal"
    CHOICE = "choice", "Gambar pilihan"
    # File video untuk soal video interaktif (diputar lewat alamat bertanda tangan, lihat videos.py).
    VIDEO = "video", "Video soal"


class QuestionImage(models.Model):
    """Gambar (atau video) pada soal. Untuk slot `choice`, `index` = nomor pilihan (0 = A); pada soal
    tarik & lepas = nomor pilihan jawaban (urutan: jawaban celah, lalu pengecoh)."""

    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="images")
    slot = models.CharField("letak", max_length=10, choices=ImageSlot.choices)
    index = models.PositiveSmallIntegerField("nomor pilihan", default=0)
    file = models.FileField("file", upload_to=RandomUploadPath("assessment-images"))
    original_filename = models.CharField("nama file asli", max_length=255, blank=True)

    class Meta:
        verbose_name = "gambar soal"
        verbose_name_plural = "gambar soal"
        constraints = [
            models.UniqueConstraint(fields=["question", "slot", "index"], name="unique_question_image_slot")
        ]


@receiver(post_delete, sender=QuestionImage)
def delete_question_image_file(sender, instance, **kwargs):
    # Sinyal (bukan override delete) agar file ikut terhapus saat soal/asesmen dihapus lewat CASCADE.
    delete_file(instance.file)
