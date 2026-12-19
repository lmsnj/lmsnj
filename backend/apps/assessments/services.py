"""Aturan bisnis lembar asesmen.

- Soal hanya bisa diubah selama BELUM ada siswa yang mulai mengerjakan (agar penilaian adil).
- Terbit hanya jika ada minimal 1 soal dan setiap soal yang dinilai otomatis punya kunci jawaban.
- Siswa mulai mengerjakan sebelum tenggat, satu kali; di bawah KKM boleh remedial (results.py). Asesmen yang ditautkan ke acara ujian hanya bisa
  dimulai siswa yang layak mendapat kartu ujian, dengan token dari kartunya (apps/exams/services.py). Batas waktu = mulai + durasi (maks. tenggat).
- Jawaban yang dikirim lewat batas waktu tetap disimpan tetapi ditandai terlambat.
- Pilihan ganda, PG kompleks, dan kategori dinilai otomatis. PG kompleks & kategori: poin penuh
  hanya jika SEMUA benar (semua pilihan benar dicentang tanpa pilihan salah / semua pernyataan
  tepat), selain itu 0. Esai kosong otomatis 0; esai berisi dinilai guru.
- Soal interaktif (isian, tarik & lepas, menjodohkan, video) dinilai otomatis di interactive.py,
  dengan mode skor sebagian atau semua-atau-nol.
- Nilai akhir terisi setelah semua jawaban dinilai.
- Pengawasan: setiap kali siswa keluar dari halaman ujian dicatat (AttemptEvent). Jika guru
  memasang batas (max_violations), jawaban sementara otomatis dikumpulkan saat batas tercapai.
"""

from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from apps.exams.services import verify_card
from apps.school_settings.services import SettingReader

from . import interactive
from .models import (
    AUTO_GRADED_KINDS,
    INTERACTIVE_KINDS,
    Answer,
    Assessment,
    Attempt,
    AttemptEvent,
    QuestionKind,
)
from .results import REMEDIAL, final_result, max_score_of

# Toleransi keterlambatan jaringan saat mengumpulkan tepat di akhir waktu.
SUBMIT_GRACE = timedelta(seconds=60)


def ensure_editable(assessment):
    if assessment.attempts.exists():
        raise ValidationError(
            {"detail": "Soal tidak bisa diubah karena sudah ada siswa yang mulai mengerjakan."}
        )


def ensure_publishable(assessment):
    questions = list(assessment.questions.all())
    if not questions:
        raise ValidationError({"is_published": "Tambahkan minimal satu soal sebelum menerbitkan."})
    missing = [str(index) for index, q in enumerate(questions, start=1) if not q.has_answer_key]
    if missing:
        raise ValidationError({"is_published": f"Soal nomor {', '.join(missing)} belum punya kunci jawaban."})


class OtherDevice(APIException):
    """409: pengerjaan terikat ke perangkat lain (asesmen `lock_device`). Frontend mengenali status ini."""

    status_code = 409
    default_detail = (
        "Ujian ini sedang dikerjakan di perangkat lain. Minta pengawas menekan "
        '"Pindah perangkat", lalu coba lagi.'
    )
    default_code = "other_device"


def check_device(attempt, device):
    """Kunci satu perangkat: perangkat pertama yang menghubungi server memegang pengerjaan;
    perangkat lain ditolak (dan dicatat untuk pengawas) sampai pengawas membuka kuncinya."""
    if not attempt.assessment.lock_device or attempt.submitted_at:
        return
    device = str(device or "").strip()[:64]
    if not device:
        raise OtherDevice("Muat ulang halaman ujian ini (tekan F5), lalu coba lagi.")
    if not attempt.device_id:
        # Diikat hanya jika masih kosong, agar dua perangkat yang bersamaan tidak sama-sama lolos.
        if Attempt.objects.filter(pk=attempt.pk, device_id="").update(device_id=device):
            attempt.device_id = device
            return
        attempt.refresh_from_db(fields=["device_id"])
    if attempt.device_id != device:
        Attempt.objects.filter(pk=attempt.pk).update(other_device_at=timezone.now())
        raise OtherDevice()


def latest_attempt(assessment, student):
    return Attempt.objects.filter(assessment=assessment, student=student).order_by("-number").first()


def start_attempt(assessment, student, token="", remedial=False):
    """Mulai mengerjakan, atau melanjutkan pengerjaan yang belum dikumpulkan (tanpa token lagi).

    `remedial=True`: mulai percobaan baru jika hasil siswa berstatus remedial (lihat results.py).
    Tanpa itu, pengerjaan yang sudah dikumpulkan dikembalikan apa adanya (untuk melihat hasil)."""
    attempts = list(Attempt.objects.filter(assessment=assessment, student=student))
    latest = max(attempts, key=lambda a: a.number, default=None)
    if latest and (not latest.submitted_at or not remedial):
        return latest
    if latest is None:
        if timezone.now() > assessment.due_at:
            raise ValidationError({"detail": "Tenggat sudah lewat, asesmen ini tidak bisa dikerjakan lagi."})
        if not assessment.is_open:
            opens = timezone.localtime(assessment.opens_at).strftime("%d/%m/%Y pukul %H.%M")
            raise ValidationError({"detail": f"Asesmen ini baru bisa dikerjakan mulai {opens}."})
        number = 1
    else:
        result = final_result(assessment, attempts, max_score_of(assessment))
        if result["status"] != REMEDIAL:
            raise ValidationError({"detail": "Kesempatan remedial tidak tersedia untuk asesmen ini."})
        if not assessment.remedial_is_open:
            opens = timezone.localtime(assessment.remedial_opens_at).strftime("%d/%m/%Y pukul %H.%M")
            raise ValidationError({"detail": f"Remedial baru bisa dikerjakan mulai {opens}."})
        number = latest.number + 1
    if assessment.exam_event_id:
        verify_card(assessment.exam_event, student, token)
    try:
        with transaction.atomic():
            return Attempt.objects.create(assessment=assessment, student=student, number=number)
    except IntegrityError:
        # Tombol mulai ditekan dua kali bersamaan: pakai pengerjaan yang sudah terbuat.
        return latest_attempt(assessment, student)


def recompute_score(attempt):
    points = list(attempt.answers.values_list("points", flat=True))
    attempt.score = sum(points, Decimal(0)) if points and None not in points else None
    attempt.save(update_fields=["score"])


def _checked_answers(questions, answers, locked=None):
    """Periksa jawaban kiriman siswa. `locked` = Attempt.checkpoint_answers (video mode latihan).
    Mengembalikan {question_id: {"choice", "choices", "text", "response", "flagged"}}."""
    given = {}
    for item in answers:
        question = questions.get(item.get("question"))
        if question is None:
            raise ValidationError({"answers": "Ada jawaban untuk soal yang tidak ada di asesmen ini."})
        count = len(question.choices)
        choice = item.get("choice")
        choices = list(item.get("choices") or [])
        if question.kind == QuestionKind.CHOICE:
            valid = choice is None or 0 <= choice < count
        elif question.kind == QuestionKind.MULTIPLE:
            valid = all(c is not None and 0 <= c < count for c in choices)
            choices = sorted(set(choices))
        elif question.kind == QuestionKind.CATEGORY:
            valid = len(choices) <= count and all(c in (None, 0, 1) for c in choices)
            choices = (choices + [None] * count)[:count]
        else:
            valid = True
        response = {}
        if question.kind in INTERACTIVE_KINDS:
            try:
                response = interactive.clean_response(question.kind, question.content, item.get("response"))
            except interactive.InvalidResponse:
                valid = False
            else:
                response = interactive.apply_locked(question, response, (locked or {}).get(str(question.id)))
        if not valid:
            raise ValidationError({"answers": "Pilihan jawaban tidak valid."})
        given[question.id] = {
            "choice": choice if question.kind == QuestionKind.CHOICE else None,
            "choices": choices if question.kind in (QuestionKind.MULTIPLE, QuestionKind.CATEGORY) else [],
            "text": item.get("text") or "",
            "response": response,
            "flagged": bool(item.get("flagged")),
        }
    return given


def auto_points(question, choice, choices):
    """Poin soal yang dinilai otomatis: penuh jika jawabannya tepat sama dengan kunci, selain itu 0."""
    if question.kind == QuestionKind.CHOICE:
        correct = choice == question.correct_choice
    elif question.kind == QuestionKind.MULTIPLE:
        correct = choices == sorted(question.correct_choices)
    else:
        correct = choices == list(question.correct_choices)
    return Decimal(question.points) if correct else Decimal(0)


def save_draft(attempt, answers):
    """Simpan jawaban sementara ke server (dipanggil otomatis beberapa detik sekali saat mengerjakan)."""
    if attempt.submitted_at:
        raise ValidationError({"detail": "Asesmen ini sudah dikumpulkan."})
    given = _checked_answers(
        {q.id: q for q in attempt.assessment.questions.all()}, answers, attempt.checkpoint_answers
    )
    attempt.draft_answers = [{"question": qid, **value} for qid, value in given.items()]
    attempt.last_seen_at = timezone.now()
    attempt.save(update_fields=["draft_answers", "last_seen_at"])
    return attempt


@transaction.atomic
def record_violation(attempt, kind):
    """Catat siswa keluar dari halaman ujian. Kumpulkan otomatis jika batas guru tercapai."""
    if attempt.submitted_at:
        return attempt  # sudah selesai: tidak ada yang perlu dicatat
    AttemptEvent.objects.create(attempt=attempt, kind=kind)
    Attempt.objects.filter(pk=attempt.pk).update(violation_count=F("violation_count") + 1)
    attempt.refresh_from_db(fields=["violation_count"])
    limit = attempt.assessment.max_violations
    if limit and attempt.violation_count >= limit:
        submit_attempt(attempt, attempt.draft_answers, auto=True)
    return attempt


@transaction.atomic
def submit_attempt(attempt, answers, auto=False):
    """`answers`: [{"question": id, "choice": int|None, "text": str}]. Soal tanpa jawaban = kosong.
    `auto=True` = dikumpulkan sistem karena batas keluar halaman tercapai."""
    if attempt.submitted_at:
        raise ValidationError({"detail": "Asesmen ini sudah dikumpulkan."})
    questions = {q.id: q for q in attempt.assessment.questions.all()}
    given = _checked_answers(questions, answers, attempt.checkpoint_answers)

    rows = []
    for question in questions.values():
        item = given.get(question.id, {})
        choice = item.get("choice")
        choices = item.get("choices") or []
        text = (item.get("text") or "").strip()
        response = {}
        if question.kind in INTERACTIVE_KINDS:
            response = item.get("response") or interactive.apply_locked(
                question, {}, attempt.checkpoint_answers.get(str(question.id))
            )
            points, _ = interactive.grade(question, response)
            choice, choices, text = None, [], ""
        elif question.kind in AUTO_GRADED_KINDS:
            if question.kind == QuestionKind.CATEGORY and not choices:
                choices = [None] * len(question.choices)
            points = auto_points(question, choice, choices)
            text = ""
        else:
            choice, choices = None, []
            points = Decimal(0) if not text else None  # esai kosong langsung 0
        rows.append(
            Answer(
                attempt=attempt,
                question=question,
                choice=choice,
                choices=choices,
                text=text,
                response=response,
                points=points,
            )
        )
    Answer.objects.bulk_create(rows)

    now = timezone.now()
    attempt.submitted_at = now
    attempt.is_late = now > attempt.deadline + SUBMIT_GRACE
    attempt.auto_submitted = auto
    attempt.draft_answers = []
    attempt.save(update_fields=["submitted_at", "is_late", "auto_submitted", "draft_answers"])
    recompute_score(attempt)
    return attempt


@transaction.atomic
def grade_answers(attempt, grades):
    """`grades`: [{"answer": id, "points": Decimal, "feedback": str}] dari guru."""
    if not attempt.submitted_at:
        raise ValidationError({"detail": "Siswa belum mengumpulkan asesmen ini."})
    answers = {a.id: a for a in attempt.answers.select_related("question")}
    for item in grades:
        answer = answers.get(item["answer"])
        if answer is None:
            raise ValidationError({"grades": "Jawaban tidak ditemukan pada pengerjaan ini."})
        if item["points"] > answer.question.points:
            raise ValidationError(
                {"grades": f"Poin maksimal untuk soal ini adalah {answer.question.points}."}
            )
        answer.points = item["points"]
        answer.feedback = item.get("feedback", answer.feedback)
        answer.save(update_fields=["points", "feedback"])
    recompute_score(attempt)
    return attempt


def checkpoint_feedback(attempt):
    """Hasil checkpoint video mode latihan yang sudah diperiksa: {question_id: {checkpoint_id: hasil}}.
    Dikirim saat melanjutkan pengerjaan agar umpan balik tidak hilang setelah halaman dimuat ulang."""
    if not attempt.checkpoint_answers:
        return {}
    questions = {str(q.id): q for q in attempt.assessment.questions.all()}
    return {
        qid: {cp: interactive.checkpoint_result(questions[qid], cp, answer) for cp, answer in locked.items()}
        for qid, locked in attempt.checkpoint_answers.items()
        if qid in questions
    }


@transaction.atomic
def check_checkpoint(attempt, question_id, checkpoint_id, response):
    """Video mode latihan: nilai satu checkpoint di server lalu kunci jawabannya (tidak bisa diganti
    setelah siswa melihat benar/salah). Memeriksa ulang checkpoint yang sudah dikunci = hasil lama."""
    attempt = Attempt.objects.select_for_update().select_related("assessment").get(pk=attempt.pk)
    if attempt.submitted_at:
        raise ValidationError({"detail": "Asesmen ini sudah dikumpulkan."})
    if timezone.now() > attempt.deadline + SUBMIT_GRACE:
        raise ValidationError({"detail": "Waktu mengerjakan sudah habis."})
    question = attempt.assessment.questions.filter(
        pk=question_id if str(question_id).isdigit() else 0, kind=QuestionKind.INTERACTIVE_VIDEO
    ).first()
    if question is None:
        raise ValidationError({"question": "Soal video tidak ditemukan di asesmen ini."})
    if question.content.get("mode") != "practice":
        raise ValidationError({"detail": "Umpan balik checkpoint hanya tersedia pada mode latihan."})
    checkpoint = interactive.find_checkpoint(question.content, checkpoint_id)
    if checkpoint is None:
        raise ValidationError({"checkpoint": "Checkpoint tidak ditemukan."})
    locked = attempt.checkpoint_answers.get(str(question.id), {})
    if checkpoint_id not in locked:
        try:
            answer = interactive.clean_checkpoint(checkpoint, response)
        except interactive.InvalidResponse:
            raise ValidationError({"response": "Jawaban tidak valid."})
        attempt.checkpoint_answers = {
            **attempt.checkpoint_answers,
            str(question.id): {**locked, checkpoint_id: answer},
        }
        attempt.save(update_fields=["checkpoint_answers"])
        locked = attempt.checkpoint_answers[str(question.id)]
    return interactive.checkpoint_result(question, checkpoint_id, locked[checkpoint_id])


def teacher_may_publish(assignment, reader=None):
    """Aturan `ujian.penerbit`: guru boleh menerbitkan/menarik asesmen kelas-mapel ini sendiri?"""
    reader = reader or SettingReader(assignment.classroom.school)
    scopes = {"classroom": assignment.classroom_id, "subject": assignment.subject_id}
    return reader.get("ujian.penerbit", **scopes) == "guru"


def set_published(assessments, publish):
    """Panitia (admin) menerbitkan / menarik banyak asesmen sekaligus lewat Jadwal Ujian.
    Semua atau tidak sama sekali; menerbitkan memakai pemeriksaan yang sama dengan tombol Terbitkan."""
    problems = []
    readers = {}
    for assessment in assessments:
        if not publish or assessment.is_published:
            continue
        assignment = assessment.teaching_assignment
        school = assignment.classroom.school
        reader = readers.setdefault(school.pk, SettingReader(school))
        errors = schedule_errors(assignment, assessment.opens_at, assessment.due_at, True, reader)
        try:
            ensure_publishable(assessment)
        except ValidationError as exc:
            errors = errors or exc.detail
        if errors:
            message = next(iter(errors.values()))
            message = message[0] if isinstance(message, list) else message
            problems.append(f"{assessment.title} ({assignment.classroom.name}): {message}")
    if problems:
        more = f" (dan {len(problems) - 5} lainnya)" if len(problems) > 5 else ""
        raise ValidationError({"detail": "Tidak ada yang diubah. " + " ".join(problems[:5]) + more})
    ids = [a.pk for a in assessments if a.is_published != publish]
    Assessment.objects.filter(pk__in=ids).update(is_published=publish, updated_at=timezone.now())
    return len(ids)


def schedule_errors(assignment, opens_at, due_at, published, reader=None, publish_key="opens_at"):
    """Aturan jadwal satu asesmen -> {field: pesan} (kosong = sah). Aturan sekolah dibaca dari
    Pengaturan Pembelajaran (tab Jadwal Ujian), boleh berbeda per kategori/mapel/kelas."""
    reader = reader or SettingReader(assignment.classroom.school)
    scopes = {"classroom": assignment.classroom_id, "subject": assignment.subject_id}
    if opens_at and due_at and opens_at >= due_at:
        return {"opens_at": "Jam dibuka harus sebelum tenggat."}
    if opens_at and due_at and reader.get("ujian.satu_hari", **scopes):
        if timezone.localdate(opens_at) != timezone.localdate(due_at):
            return {"due_at": "Tenggat harus di hari yang sama dengan jam dibuka (aturan sekolah: asesmen hanya "
                    "dikerjakan pada hari jadwalnya)."}  # fmt: skip
    if published and not opens_at and reader.get("ujian.wajib_jadwal", **scopes):
        return {publish_key: "Isi jam dibuka dulu: sekolah mewajibkan asesmen dijadwalkan sebelum terbit."}
    return {}


SCHEDULE_FIELDS = ("opens_at", "due_at", "duration_minutes")


def apply_schedule(assessments, data, user):
    """Jadwal Ujian (panitia): ubah jam dibuka / tenggat / durasi banyak asesmen sekaligus.

    `data` = hasil ScheduleSerializer (field yang tidak ada = tidak diubah). Jadwal yang diatur panitia
    terkunci bagi guru (`scheduled_by`); `release` = serahkan kembali ke guru (jadwal tidak diubah).
    Semua atau tidak sama sekali: jika satu asesmen jadi tidak masuk akal, tidak ada yang disimpan."""
    if data.get("release"):
        ids = [a.pk for a in assessments]
        Assessment.objects.filter(pk__in=ids).update(scheduled_by=None, updated_at=timezone.now())
        return len(ids)
    fields = [field for field in SCHEDULE_FIELDS if field in data]
    problems = []
    readers = {}  # satu pembaca pengaturan per sekolah
    for assessment in assessments:
        for field in fields:
            setattr(assessment, field, data[field])
        assessment.scheduled_by = user
        assignment = assessment.teaching_assignment
        school = assignment.classroom.school
        reader = readers.setdefault(school.pk, SettingReader(school))
        errors = schedule_errors(
            assignment, assessment.opens_at, assessment.due_at, assessment.is_published, reader
        )
        if errors:
            problems.append(
                f"{assessment.title} ({assignment.classroom.name}): {next(iter(errors.values()))}"
            )
    if problems:
        more = f" (dan {len(problems) - 5} lainnya)" if len(problems) > 5 else ""
        raise ValidationError({"detail": "Jadwal tidak disimpan. " + " ".join(problems[:5]) + more})
    with transaction.atomic():
        for assessment in assessments:
            assessment.save(update_fields=[*fields, "scheduled_by", "updated_at"])
    return len(assessments)


def _title_key(title):
    return " ".join(title.lower().split())


def review_opens_at(assessment):
    """Sejak kapan siswa boleh melihat rincian hasil (soal, jawabannya, poin per soal) dan kunci jawaban.

    = tenggat terakhir (termasuk remedial) asesmen ini DAN asesmen kembarnya yang terbit di kelas lain
    (mapel + judul + tahun ajaran sama, mis. hasil Salin ke Kelas Lain; aturan sama dengan rekap asesmen).
    Alasannya: soal kembar dikerjakan bergantian per sesi/kelas, jadi rincian kelas yang selesai duluan
    bisa difoto dan dibagikan ke kelas yang belum ujian."""
    assignment = assessment.teaching_assignment
    classroom = assignment.classroom
    latest = assessment.last_due_at
    twins = Assessment.objects.filter(
        teaching_assignment__classroom__school_id=classroom.school_id,
        teaching_assignment__classroom__academic_year=classroom.academic_year,
        teaching_assignment__subject_id=assignment.subject_id,
        is_published=True,
    ).exclude(pk=assessment.pk)
    key = _title_key(assessment.title)
    for twin in twins.only("title", "due_at", "remedial_attempts", "remedial_due_at"):
        if _title_key(twin.title) == key and twin.last_due_at > latest:
            latest = twin.last_due_at
    return latest
