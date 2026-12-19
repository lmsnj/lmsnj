"""Pengaturan ujian sekaligus banyak asesmen (halaman Jadwal Ujian, panitia/admin).

Isian yang dikirim saja yang diubah. Setiap asesmen diperiksa `AssessmentSerializer` (aturan sama dengan form
Info Asesmen: KKM-remedial, tenggat remedial, kartu ujian, pengawas). Semua atau tidak sama sekali; asesmen
yang diubah terkunci bagi guru (`scheduled_by`), sama dengan tombol Terapkan jadwal.
"""

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .schedule_excel import serializer_errors
from .serializers import AssessmentSerializer

FIELDS = (
    "passing_score",
    "remedial_attempts",
    "remedial_due_at",
    "remedial_opens_at",
    "show_answers",
    "max_violations",
    "require_fullscreen",
    "shuffle_questions",
    "shuffle_choices",
    "lock_device",
    "exam_event",
    "proctors",
)


def apply_settings(request, assessments, settings):
    unknown = set(settings) - set(FIELDS)
    if unknown:
        raise ValidationError({"settings": f"Isian tidak dikenal: {', '.join(sorted(unknown))}."})
    if not settings:
        raise ValidationError({"settings": "Pilih setidaknya satu pengaturan yang diubah."})

    serializers, problems = [], []
    for assessment in assessments:
        serializer = AssessmentSerializer(
            assessment, data=settings, partial=True, context={"request": request}
        )
        if serializer.is_valid():
            serializers.append(serializer)
        else:
            name = f"{assessment.teaching_assignment.classroom.name} – {assessment.title}"
            problems += [f"{name}: {message}" for message in serializer_errors(serializer.errors)]
    if problems:
        raise ValidationError({"detail": "Pengaturan tidak disimpan. " + " ".join(problems[:10])})

    with transaction.atomic():
        for serializer in serializers:
            assessment = serializer.save()
            if assessment.scheduled_by_id != request.user.id:
                assessment.scheduled_by = request.user  # diatur panitia: terkunci bagi guru
                assessment.save(update_fields=["scheduled_by"])
    return len(serializers)
