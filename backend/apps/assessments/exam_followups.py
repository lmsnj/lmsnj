"""Peserta ujian SUSULAN dan REMEDIAL untuk Dokumen Ujian (panitia, baca saja). Bentuk datanya sama dengan
`exam_documents` (sesi -> ruang -> siswa), tetapi siswanya hanya yang wajib ikut pada tanggal itu.

Lembar harus tetap benar bila dicetak ulang SETELAH ujian, jadi peserta tidak dibaca dari status saat ini saja:
- Susulan: asesmen terbit yang ujian utamanya sudah selesai, siswa yang tidak ikut ujian utama. Yang mengerjakan
  pada tanggal susulan = hadir; yang sudah menyusul di hari sebelumnya tidak dicantumkan lagi. Jam & tempat
  susulan tidak disimpan di sistem, diketik panitia di halaman cetak (`time` sesi kosong).
- Remedial: pengerjaan UTAMA di bawah KKM, pada asesmen yang jadwal remedialnya mencakup tanggal itu. Siswa yang
  lulus remedial hari itu tetap tercantum (hadir); yang selesai di hari sebelumnya tidak.
"""

from datetime import timedelta

from django.utils import timezone

from apps.accounts.models import Role, User

from .exam_documents import MAIN, _hhmm, _local, exam_documents, exam_name, room_data, session_numbers
from .exam_recap import _year, examined, years_of
from .models import Assessment, Attempt
from .results import REMEDIAL as STILL_REMEDIAL
from .results import final_result, max_score_of, percentage
from .serializers import proctor_options

MAKEUP = "makeup"
REMEDIAL = "remedial"
DOCUMENT_TYPES = [MAIN, MAKEUP, REMEDIAL]


def _state(attempt):
    return "submitted" if attempt.submitted_at else "in_progress"


def main_end(assessment):
    """Akhir ujian utama: jam dibuka + durasi (maks. tenggat); tanpa jam dibuka = tenggat."""
    if assessment.opens_at and assessment.duration_minutes:
        return min(assessment.opens_at + timedelta(minutes=assessment.duration_minutes), assessment.due_at)
    return assessment.due_at


def is_rescheduled(assessment, attempts, date):
    """True jika jam dibuka DIPINDAH ke tanggal susulan ini: sudah ada pengerjaan sebelum tanggal itu."""
    return (
        assessment.opens_at is not None
        and _local(assessment.opens_at).date() == date
        and any(a.number == 1 and _local(a.started_at).date() < date for a in attempts)
    )


def makeup_status(attempts, date, main_ends=None):
    """Status siswa di susulan tanggal `date`, None = bukan peserta. `main_ends` diisi jika ujian utamanya di
    tanggal yang sama: pengerjaan yang dimulai sebelum itu = ikut ujian utama."""
    first = next((a for a in attempts if a.number == 1), None)
    if first is None:
        return "absent"
    started = _local(first.started_at)
    if started.date() != date:
        return None if started.date() < date else "absent"
    if main_ends and first.started_at < main_ends:
        return None
    return _state(first)


def remedial_status(assessment, attempts, max_score, date):
    """Status siswa di remedial tanggal `date`, None = bukan peserta."""
    first = next((a for a in attempts if a.number == 1), None)
    score = percentage(first.score, max_score) if first and first.submitted_at else None
    if score is None or score >= assessment.passing_score:
        return None
    retakes = [a for a in attempts if a.number > 1]
    today = [a for a in retakes if _local(a.started_at).date() == date]
    if today:
        return _state(max(today, key=lambda a: a.number))
    if any(_local(a.started_at).date() < date for a in retakes):
        # Sudah remedial di hari sebelumnya: ikut lagi hanya jika masih di bawah KKM & punya kesempatan.
        if final_result(assessment, attempts, max_score)["status"] != STILL_REMEDIAL:
            return None
    return "absent"


def _load(school, year, q, **filters):
    """(asesmen terbit yang diujikan, siswa aktif per kelas, pengerjaan per asesmen-siswa)."""
    is_examined = examined(school)
    assessments = [
        a
        for a in Assessment.objects.filter(
            is_published=True,
            teaching_assignment__classroom__school=school,
            teaching_assignment__classroom__academic_year=year,
            title__icontains=q.strip(),
            **filters,
        )
        .select_related("teaching_assignment__subject", "teaching_assignment__classroom")
        .prefetch_related("proctors", "questions")
        .order_by("id")
        if is_examined(a.teaching_assignment)
    ]
    roster = {}
    for student in (
        User.objects.filter(
            role=Role.STUDENT,
            is_active=True,
            classroom_id__in={a.teaching_assignment.classroom_id for a in assessments},
        )
        .order_by("full_name")
        .values("id", "full_name", "nis", "username", "classroom_id")
    ):
        roster.setdefault(student.pop("classroom_id"), []).append(student)
    attempts = {}
    for attempt in Attempt.objects.filter(assessment__in=assessments).defer(
        "draft_answers", "checkpoint_answers"
    ):
        attempts.setdefault(attempt.assessment_id, {}).setdefault(attempt.student_id, []).append(attempt)
    return assessments, roster, attempts


def _participants(students, attempts, status_of):
    result = []
    for student in students:
        status = status_of(attempts.get(student["id"], []))
        if status:
            result.append({**student, "status": status})
    return result


def _sorted(rooms):
    return sorted(rooms, key=lambda r: (r["classroom"]["name"], r["subject"]["name"]))


def _makeup(school, date, year, q):
    now = timezone.now()
    assessments, roster, attempts = _load(school, year, q)
    rooms, titles = [], []
    for a in assessments:
        by_student = attempts.get(a.id, {})
        moved = is_rescheduled(a, [x for items in by_student.values() for x in items], date)
        ends = main_end(a)
        end_day = _local(ends).date()
        if not moved and (ends > now or end_day > date):
            continue  # ujian utamanya belum selesai: belum ada yang "tidak ikut"
        same_day = ends if not moved and end_day == date else None
        students = _participants(
            roster.get(a.teaching_assignment.classroom_id, []),
            by_student,
            lambda items, same_day=same_day: makeup_status(items, date, same_day),
        )
        if students:
            titles.append(a.title)
            rooms.append(room_data(a, students, started=date <= timezone.localdate()))
    sessions = [{"number": None, "time": "", "rooms": _sorted(rooms)}] if rooms else []
    return {"sessions": sessions, "exam_name": exam_name(titles)}


def _remedial(school, date, year, q):
    now = timezone.now()
    assessments, roster, attempts = _load(
        school, year, q, passing_score__isnull=False, remedial_attempts__gt=0
    )
    by_time, titles, dates, unscheduled = {}, [], set(), []
    waiting = 0
    for a in assessments:
        ta = a.teaching_assignment
        by_student = attempts.get(a.id, {})
        opens = _local(a.remedial_opens_at)
        max_score = max_score_of(a)
        students = _participants(
            roster.get(ta.classroom_id, []),
            by_student,
            lambda items, a=a, m=max_score: remedial_status(a, items, m, date),
        )
        in_window = opens is not None and opens.date() <= date <= _local(a.last_due_at).date()
        if opens is None or in_window:
            waiting += sum(
                1
                for student in roster.get(ta.classroom_id, [])
                for x in by_student.get(student["id"], [])
                if x.number == 1 and x.submitted_at and x.score is None
            )
        if not students:
            continue
        if opens is None:
            if a.last_due_at >= now:
                unscheduled.append(
                    {
                        "id": a.id,
                        "classroom": ta.classroom.name,
                        "subject": ta.subject.name,
                        "count": len(students),
                    }
                )
            continue
        dates.add(opens.date())
        if not in_window:
            continue
        titles.append(a.title)
        room = room_data(a, students, started=a.remedial_opens_at <= now)
        # Durasi hanya untuk satu mapel; siswa mengerjakan beberapa mapel bergiliran sampai tenggat remedial,
        # jadi waktu di lembar = seluruh jadwal remedial.
        room["assessment"].update(opens_at=a.remedial_opens_at, due_at=a.last_due_at, duration_minutes=None)
        by_time.setdefault(opens.time(), []).append(room)
    numbers = session_numbers(by_time)
    return {
        "sessions": [
            {"number": numbers[at], "time": _hhmm(at), "rooms": _sorted(by_time[at])}
            for at in sorted(by_time)
        ],
        "exam_name": exam_name(titles),
        "remedial_dates": sorted(dates),
        "unscheduled": sorted(unscheduled, key=lambda u: (u["classroom"], u["subject"])),
        "waiting_grades": waiting,
    }


def documents(school, date, year=None, q="", kind=MAIN):
    """Data Dokumen Ujian untuk ujian utama, susulan, atau remedial."""
    if kind == MAIN or school is None:
        return {"type": kind, **exam_documents(school, date, year, q)}
    year = _year(school, year)
    build = _makeup if kind == MAKEUP else _remedial
    return {
        "type": kind,
        "date": date,
        "academic_year": year,
        "years": years_of(school),
        "q": q,
        "teachers": [{"id": t.id, "full_name": t.full_name, "nip": t.nip} for t in proctor_options(school)],
        **build(school, date, year, q),
    }
