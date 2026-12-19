"""Salin asesmen ke kelas lain (mapel sama), mis. soal Bahasa Indonesia yang dipakai banyak jurusan.

Setiap kelas mendapat salinan SENDIRI (bukan satu asesmen bersama), jadi tenggat, nilai, KKM, remedial,
dan hasil tetap per kelas. Salinan selalu DRAF agar guru kelas tujuan memeriksa lalu menerbitkannya.
Pengerjaan siswa tidak ikut. Gambar/video soal disalin ke file baru karena file ikut terhapus saat
soal dihapus (sinyal post_delete) — file bersama akan hilang dari salinan lain.
"""

from django.core.files import File
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Assessment, Question, QuestionImage

ASSESSMENT_FIELDS = [
    "title",
    "instructions",
    "duration_minutes",
    "show_answers",
    "max_violations",
    "require_fullscreen",
    "passing_score",
    "remedial_attempts",
    "shuffle_questions",
    "shuffle_choices",
    "lock_device",
]
QUESTION_FIELDS = [
    "order",
    "kind",
    "stimulus",
    "group",
    "text",
    "text_direction",
    "points",
    "choices",
    "correct_choice",
    "correct_choices",
    "category_labels",
    "content",
    "answer_key",
    "scoring_mode",
]


def event_covers(event, classroom):
    """Acara ujian berlaku untuk kelas ini (sekolah, tahun ajaran, dan tingkat sama)."""
    return (
        event.school_id == classroom.school_id
        and event.academic_year == classroom.academic_year
        and (not event.grades or classroom.grade in event.grades)
    )


def _copy_file(source, target, saved):
    try:
        with source.open("rb") as handle:
            target.save(source.name, File(handle), save=False)
    except FileNotFoundError:
        raise ValidationError(
            {"detail": "Ada gambar/video soal yang hilang dari server sehingga tidak bisa disalin."}
        )
    saved.append(target)


def _title_key(title):
    return " ".join(title.lower().split())


def panitia_schedule(target, title):
    """Asesmen yang dijadwalkan panitia (Jadwal Ujian) di kelas-mapel tujuan, sebagai acuan jadwal salinan.

    Tanpa ini salinan membawa jam kelas asal, padahal panitia sering memberi tiap kelas sesi berbeda
    (mis. X TPTL pukul 10.30, X RPL 1 pukul 08.00). Utamakan judul yang sama; jika tidak ada, pakai jadwal
    panitia yang belum lewat asalkan hanya satu jadwal. None = tidak ada acuan (jadwal mengikuti asal)."""
    scheduled = list(
        Assessment.objects.filter(
            teaching_assignment__classroom_id=target.classroom_id,
            teaching_assignment__subject_id=target.subject_id,
            scheduled_by__isnull=False,
        ).order_by("id")
    )
    same_title = [a for a in scheduled if _title_key(a.title) == _title_key(title)]
    if same_title:
        return same_title[0]
    upcoming = [a for a in scheduled if a.due_at >= timezone.now()]
    if len({(a.opens_at, a.due_at, a.duration_minutes) for a in upcoming}) == 1:
        return upcoming[0]
    return None


def _remedial_opens_for(remedial_opens_at, remedial_due_at, due_at):
    last_due = remedial_due_at if remedial_due_at and remedial_due_at > due_at else due_at
    return remedial_opens_at if remedial_opens_at and remedial_opens_at < last_due else None


def copy_assessment(assessment, targets, user, due_at=None):
    """Salin `assessment` (pengaturan + soal + gambar/video) ke setiap kelas-mapel di `targets`.

    `due_at` kosong = tenggat asal. Jam buka & tenggat remedial ikut bergeser sejauh tenggat utama.
    Jika kelas tujuan sudah dijadwalkan panitia (`panitia_schedule`), salinan memakai jam dibuka, tenggat,
    dan durasi panitia itu dan ikut terkunci panitia (`scheduled_by`).
    Semua atau tidak sama sekali. Mengembalikan daftar asesmen baru."""
    due_at = due_at or assessment.due_at
    shift = due_at - assessment.due_at
    remedial_due_at = assessment.remedial_due_at + shift if assessment.remedial_due_at else None
    remedial_opens_at = assessment.remedial_opens_at + shift if assessment.remedial_opens_at else None
    opens_at = assessment.opens_at + shift if assessment.opens_at else None
    questions = list(assessment.questions.prefetch_related("images"))
    saved_files = []
    copies = []
    try:
        with transaction.atomic():
            for target in targets:
                event = assessment.exam_event
                fields = {field: getattr(assessment, field) for field in ASSESSMENT_FIELDS}
                schedule = {
                    "due_at": due_at,
                    "opens_at": opens_at,
                    "remedial_due_at": remedial_due_at,
                    "remedial_opens_at": remedial_opens_at,
                }
                panitia = panitia_schedule(target, assessment.title)
                if panitia:
                    fields["duration_minutes"] = panitia.duration_minutes
                    schedule = {
                        "due_at": panitia.due_at,
                        "opens_at": panitia.opens_at,
                        # Tenggat remedial tidak boleh sebelum tenggat utama yang baru.
                        "remedial_due_at": (
                            remedial_due_at if remedial_due_at and remedial_due_at > panitia.due_at else None
                        ),
                        # Hari remedial biasanya tanggal tetap untuk semua kelas: ikut asesmen asal
                        # selama masih sebelum tenggat remedial salinan.
                        "remedial_opens_at": _remedial_opens_for(
                            assessment.remedial_opens_at, remedial_due_at, panitia.due_at
                        ),
                        "scheduled_by": panitia.scheduled_by,
                    }
                copy = Assessment.objects.create(
                    teaching_assignment=target,
                    # Acara ujian hanya ikut jika kelas tujuan termasuk acara itu.
                    exam_event=event if event and event_covers(event, target.classroom) else None,
                    is_published=False,
                    created_by=user,
                    **schedule,
                    **fields,
                )
                for question in questions:
                    new_question = Question.objects.create(
                        assessment=copy, **{field: getattr(question, field) for field in QUESTION_FIELDS}
                    )
                    for image in question.images.all():
                        new_image = QuestionImage(
                            question=new_question,
                            slot=image.slot,
                            index=image.index,
                            original_filename=image.original_filename,
                        )
                        _copy_file(image.file, new_image.file, saved_files)
                        new_image.save()
                copies.append(copy)
    except Exception:
        # Data dibatalkan transaksi; file yang sudah tersalin dihapus agar tidak menjadi sampah.
        for field_file in saved_files:
            field_file.storage.delete(field_file.name)
        raise
    return copies
