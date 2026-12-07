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
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import ProctorAction
from .services import latest_attempt

# Perangkat dianggap masih terhubung jika menghubungi server dalam rentang ini. Halaman ujian
# menyimpan jawaban sementara minimal tiap 30 detik (lihat TakeAssessment.jsx).
ONLINE_SECONDS = 75
MAX_MINUTES = 180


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
    return {"server_time": now, "question_count": question_count, "rows": rows}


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
