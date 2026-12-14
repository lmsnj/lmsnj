"""Salin asesmen ke kelas lain (mapel sama), mis. soal Bahasa Indonesia yang dipakai banyak jurusan.

Setiap kelas mendapat salinan SENDIRI (bukan satu asesmen bersama), jadi tenggat, nilai, KKM, remedial,
dan hasil tetap per kelas. Salinan selalu DRAF agar guru kelas tujuan memeriksa lalu menerbitkannya.
Pengerjaan siswa tidak ikut. Gambar/video soal disalin ke file baru karena file ikut terhapus saat
soal dihapus (sinyal post_delete) — file bersama akan hilang dari salinan lain.
"""

from django.core.files import File
from django.db import transaction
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


def copy_assessment(assessment, targets, user, due_at=None):
    """Salin `assessment` (pengaturan + soal + gambar/video) ke setiap kelas-mapel di `targets`.

    `due_at` kosong = tenggat asal. Jam buka & tenggat remedial ikut bergeser sejauh tenggat utama.
    Semua atau tidak sama sekali. Mengembalikan daftar asesmen baru."""
    due_at = due_at or assessment.due_at
    shift = due_at - assessment.due_at
    remedial_due_at = assessment.remedial_due_at + shift if assessment.remedial_due_at else None
    opens_at = assessment.opens_at + shift if assessment.opens_at else None
    questions = list(assessment.questions.prefetch_related("images"))
    saved_files = []
    copies = []
    try:
        with transaction.atomic():
            for target in targets:
                event = assessment.exam_event
                copy = Assessment.objects.create(
                    teaching_assignment=target,
                    due_at=due_at,
                    opens_at=opens_at,
                    remedial_due_at=remedial_due_at,
                    # Acara ujian hanya ikut jika kelas tujuan termasuk acara itu.
                    exam_event=event if event and event_covers(event, target.classroom) else None,
                    is_published=False,
                    created_by=user,
                    **{field: getattr(assessment, field) for field in ASSESSMENT_FIELDS},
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
