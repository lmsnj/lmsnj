"""Panel pengawas ujian (CBT): keadaan setiap siswa + tindakan pengawas.

Tindakan:
- tambah waktu  : batas waktu = (batas lama, atau sekarang jika sudah lewat) + N menit.
- buka kembali  : pengerjaan yang sudah dikumpulkan dibuka lagi, jawabannya dipulihkan sebagai
                  jawaban sementara (mis. terkumpul otomatis karena keluar halaman, atau salah tekan).
- ulang dari awal: pengerjaan dihapus, siswa mulai lagi dari nol (mis. salah akun).
Setiap tindakan dicatat di ProctorAction.
"""

import math
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.academics.selectors import team_assignments_for
from apps.accounts.models import Role, User
from apps.exams.committee import is_committee

from .models import Assessment, ProctorAction
from .services import latest_attempt

# Perangkat dianggap masih terhubung jika menghubungi server dalam rentang ini. Halaman ujian
# menyimpan jawaban sementara minimal tiap 30 detik (lihat TakeAssessment.jsx).
ONLINE_SECONDS = 75
MAX_MINUTES = 180


def proctorable(user, school):
    """Asesmen yang boleh diawasi: admin & panitia ujian semua asesmen sekolah, guru = asesmen tim-nya +
    yang menunjuknya sebagai pengawas (guru mana pun di sekolah itu)."""
    if is_committee(user, school):  # admin & panitia ujian: semua asesmen sekolah
        return Assessment.objects.filter(teaching_assignment__classroom__school=school)
    team = Assessment.objects.filter(teaching_assignment__in=team_assignments_for(user, school))
    if user.role != Role.TEACHER:
        return team
    chosen = Assessment.objects.filter(proctors=user, teaching_assignment__classroom__school=school)
    return Assessment.objects.filter(Q(pk__in=team.values("pk")) | Q(pk__in=chosen.values("pk")))


def assessment_info(assessment, user=None):
    ta = assessment.teaching_assignment
    return {
        "id": assessment.id,
        "title": assessment.title,
        "subject_name": ta.subject.name,
        "classroom_name": ta.classroom.name,
        "due_at": assessment.due_at,
        "duration_minutes": assessment.duration_minutes,
        "is_published": assessment.is_published,
        "lock_device": assessment.lock_device,
    }


def _window_row(assessment, phase, opens_at, due_at, counts, extra):
    started, submitted = counts
    return {
        **assessment_info(assessment),
        **extra,
        "phase": phase,
        "opens_at": opens_at,
        "due_at": due_at,
        "started": started,
        "submitted": submitted,
    }


def proctoring_list(user, school, days=3):
    """Menu Pengawasan Ujian: asesmen terbit yang belum lewat lebih dari `days` hari. Satu baris per waktu
    ujian: "main" (ujian utama) dan "remedial" (jika remedial punya jam dibuka sendiri), agar pengawas
    menemukan ujian remedial di harinya."""
    since = timezone.now() - timedelta(days=days)
    has_remedial = Q(remedial_attempts__gt=0, remedial_due_at__gte=since)
    main, remedial = Q(attempts__number=1), Q(attempts__number__gt=1)
    done = Q(attempts__submitted_at__isnull=False)
    queryset = (
        proctorable(user, school)
        .filter(Q(due_at__gte=since) | has_remedial, is_published=True)
        .select_related("teaching_assignment__subject", "teaching_assignment__classroom")
        .prefetch_related("proctors")
        .annotate(
            started=Count("attempts", filter=main, distinct=True),
            submitted=Count("attempts", filter=main & done, distinct=True),
            # Dihitung per siswa: satu siswa bisa beberapa kali remedial.
            remedial_started=Count("attempts__student", filter=remedial, distinct=True),
            remedial_submitted=Count("attempts__student", filter=remedial & done, distinct=True),
        )
        .order_by("due_at", "id")
    )
    chosen = set(user.proctored_assessments.values_list("pk", flat=True))
    student_counts = dict(
        User.objects.filter(role=Role.STUDENT, is_active=True, classroom__school=school)
        .order_by()
        .values_list("classroom_id")
        .annotate(total=Count("id"))
    )
    rows = []
    for a in queryset:
        classroom = a.teaching_assignment.classroom
        extra = {
            "grade": classroom.grade,
            "student_count": student_counts.get(classroom.id, 0),
            "is_proctor": a.id in chosen,
            "proctor_names": [u.full_name for u in a.proctors.all()],
        }
        own_window = bool(a.remedial_attempts and a.remedial_opens_at)
        if a.due_at >= since or not own_window:
            rows.append(_window_row(a, "main", a.opens_at, a.due_at, (a.started, a.submitted), extra))
        remedial_due = a.remedial_due_at or a.due_at
        if own_window and remedial_due >= since:
            counts = (a.remedial_started, a.remedial_submitted)
            rows.append(_window_row(a, "remedial", a.remedial_opens_at, remedial_due, counts, extra))
    return rows


def is_answered(item):
    """Satu isian jawaban sementara/akhir sudah terisi?"""
    return bool(
        item.get("choice") is not None
        or any(c is not None for c in item.get("choices") or [])
        or (item.get("text") or "").strip()
        or item.get("response")
    )


def attempt_state(attempt, now, question_count):
    if attempt is None:
        return None
    if attempt.submitted_at:
        answered = sum(1 for a in attempt.answers.all() if is_answered(a.__dict__))
        flagged = 0
    else:
        answered = sum(1 for item in attempt.draft_answers if is_answered(item))
        flagged = sum(1 for item in attempt.draft_answers if item.get("flagged"))
    seen = attempt.last_seen_at or attempt.started_at
    return {
        "id": attempt.id,
        "number": attempt.number,
        "status": "submitted" if attempt.submitted_at else "in_progress",
        "started_at": attempt.started_at,
        "deadline": attempt.deadline,
        "submitted_at": attempt.submitted_at,
        "last_seen_at": seen,
        "online": not attempt.submitted_at and (now - seen).total_seconds() <= ONLINE_SECONDS,
        "answered": answered,
        "flagged": flagged,
        "question_count": question_count,
        "violation_count": attempt.violation_count,
        "auto_submitted": attempt.auto_submitted,
        "is_late": attempt.is_late,
        "extra_minutes": attempt.extra_minutes,
        "device_locked": bool(attempt.device_id),
        "other_device_at": attempt.other_device_at,
    }


def monitor(assessment):
    """Semua siswa kelas + pengerjaan terbarunya (remedial jika ada)."""
    now = timezone.now()
    question_count = assessment.questions.count()
    latest = {}
    for attempt in assessment.attempts.prefetch_related("answers").order_by("number"):
        latest[attempt.student_id] = attempt
    students = assessment.teaching_assignment.classroom.students.filter(is_active=True).order_by("full_name")
    rows = [
        {
            "student": {"id": s.id, "full_name": s.full_name, "nis": s.nis, "username": s.username},
            "attempt": attempt_state(latest.get(s.id), now, question_count),
        }
        for s in students
    ]
    return {
        "server_time": now,
        "assessment": assessment_info(assessment),
        "question_count": question_count,
        "rows": rows,
    }


def _extend(attempt, minutes, now):
    """Tambah `extra_minutes` agar batas waktu = max(batas lama, sekarang) + minutes."""
    target = max(attempt.deadline, now) + timedelta(minutes=minutes)
    attempt.extra_minutes += math.ceil((target - attempt.deadline).total_seconds() / 60)


def _clean_minutes(minutes, required=True):
    try:
        minutes = int(minutes)
    except (TypeError, ValueError):
        minutes = 0
    if minutes < (1 if required else 0) or minutes > MAX_MINUTES:
        low = 1 if required else 0
        raise ValidationError({"minutes": f"Isi jumlah menit {low}-{MAX_MINUTES}."})
    return minutes


@transaction.atomic
def apply(assessment, student, action, minutes, actor):
    """Jalankan satu tindakan pengawas untuk satu siswa. Mengembalikan pesan singkat."""
    attempt = latest_attempt(assessment, student)
    now = timezone.now()
    if action == ProctorAction.Kind.ADD_TIME:
        minutes = _clean_minutes(minutes)
        if attempt is None or attempt.submitted_at:
            raise ValidationError({"detail": f"{student.full_name} tidak sedang mengerjakan."})
        _extend(attempt, minutes, now)
        attempt.save(update_fields=["extra_minutes"])
        message = f"Waktu {student.full_name} ditambah {minutes} menit."
    elif action == ProctorAction.Kind.REOPEN:
        minutes = _clean_minutes(minutes, required=False)
        if attempt is None or not attempt.submitted_at:
            raise ValidationError({"detail": f"{student.full_name} belum mengumpulkan."})
        # Jawaban akhir dikembalikan menjadi jawaban sementara; nilai & penilaian esai ikut terhapus.
        attempt.draft_answers = [
            {
                "question": a.question_id,
                "choice": a.choice,
                "choices": a.choices,
                "text": a.text,
                "response": a.response,
                "flagged": False,
            }
            for a in attempt.answers.all()
            if is_answered(a.__dict__)
        ]
        attempt.answers.all().delete()
        attempt.submitted_at = None
        attempt.score = None
        attempt.is_late = False
        attempt.auto_submitted = False
        # Hitungan keluar halaman dimulai lagi (catatannya tetap ada), agar tidak langsung
        # terkumpul otomatis lagi pada pelanggaran berikutnya.
        attempt.violation_count = 0
        attempt.device_id = ""  # boleh dilanjutkan di perangkat mana pun
        if minutes or attempt.deadline <= now:
            _extend(attempt, minutes or 5, now)
            minutes = minutes or 5
        attempt.save()
        message = f"Pengerjaan {student.full_name} dibuka kembali."
    elif action == ProctorAction.Kind.UNLOCK:
        if attempt is None or attempt.submitted_at:
            raise ValidationError({"detail": f"{student.full_name} tidak sedang mengerjakan."})
        attempt.device_id = ""
        attempt.save(update_fields=["device_id"])
        minutes = 0
        message = f"Kunci perangkat {student.full_name} dibuka. Siswa bisa melanjutkan di perangkat lain."
    elif action == ProctorAction.Kind.RESET:
        if attempt is None:
            raise ValidationError({"detail": f"{student.full_name} belum mulai mengerjakan."})
        if attempt.number == 1 and now > assessment.due_at:
            raise ValidationError(
                {
                    "detail": "Tenggat asesmen sudah lewat sehingga siswa tidak bisa mulai lagi. Pakai Buka Kembali."
                }
            )
        attempt.delete()
        minutes = 0
        message = f"Pengerjaan {student.full_name} dihapus. Siswa bisa mulai dari awal."
    else:
        raise ValidationError({"action": "Tindakan tidak dikenal."})
    ProctorAction.objects.create(
        assessment=assessment, student=student, actor=actor, kind=action, minutes=minutes
    )
    return message
