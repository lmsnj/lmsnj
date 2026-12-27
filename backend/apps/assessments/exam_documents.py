"""Dokumen ujian (panitia, baca saja): data untuk Daftar Hadir, Berita Acara, dan Daftar Siswa per Lab.

Pada satu TANGGAL, satu "ruang" = satu asesmen kelas-mapel yang ujian hari itu, dikelompokkan per SESI (jam dibuka).
- Asesmen yang dipakai: yang TERBIT; jika kelas-mapel itu belum punya yang terbit, draf yang sudah dijadwalkan
  panitia (agar dokumen bisa dicetak sebelum diterbitkan).
- Nomor sesi tetap sepanjang masa ujian: jam-jam dibuka di jadwal panitia (judul berisi `q`, tahun ajaran sama)
  diurutkan, jam paling pagi = Sesi 1. Jadi kelas yang selalu 09.15 selalu "Sesi 2", walau hari itu tidak ada
  sesi 08.00.
- Pengawas = `Assessment.proctors` yang diisi panitia. Penggantinya dipilih di halaman cetak (guru aktif sekolah
  dikirim di `teachers`), karena pengawas bisa berhalangan mendadak.
- Kehadiran siswa dari pengerjaan: punya pengerjaan = hadir (`submitted` / `in_progress`), tanpa = `absent`.
"""

from collections import Counter

from django.db.models import Count, Q
from django.utils import timezone

from apps.accounts.models import Role, User

from .exam_recap import _year, examined, years_of
from .models import Assessment, Attempt
from .serializers import proctor_options

MAIN = "main"  # ujian utama; susulan & remedial: exam_followups.py


def _local(dt):
    return timezone.localtime(dt) if dt else None


def _hhmm(moment):
    return moment.strftime("%H.%M")


def exam_name(titles):
    """Nama ujian dari judul asesmen: bagian sebelum " - " yang paling sering (mis. "SUMATIF AKHIR SEMESTER
    (SAS) - Matematika" -> "SUMATIF AKHIR SEMESTER (SAS)")."""
    names = [title.split(" - ")[0].strip() for title in titles if title.strip()]
    return Counter(names).most_common(1)[0][0] if names else ""


def session_numbers(times):
    """{jam: nomor sesi} dari daftar jam dibuka (fungsi murni): jam berbeda diurutkan, mulai Sesi 1."""
    return {slot: index + 1 for index, slot in enumerate(sorted(set(times)))}


def room_data(a, students, started):
    """Satu ruang (asesmen kelas-mapel) beserta siswa & pengawasnya."""
    ta = a.teaching_assignment
    return {
        "assessment": {
            "id": a.id,
            "title": a.title,
            "is_published": a.is_published,
            "opens_at": a.opens_at,
            "due_at": a.due_at,
            "duration_minutes": a.duration_minutes,
            "started": started,
        },
        "classroom": {"id": ta.classroom_id, "name": ta.classroom.name, "grade": ta.classroom.grade},
        "subject": {"id": ta.subject_id, "name": ta.subject.name},
        "proctors": [
            {"id": p.id, "full_name": p.full_name, "nip": p.nip}
            for p in sorted(a.proctors.all(), key=lambda p: p.full_name)
        ],
        "students": students,
    }


def exam_documents(school, date, year=None, q=""):
    empty = {
        "date": date,
        "academic_year": "",
        "years": [],
        "q": q,
        "exam_name": "",
        "sessions": [],
        "teachers": [],
    }
    if school is None:  # Super Admin belum membuka sekolah
        return empty
    year = _year(school, year)
    is_examined = examined(school)
    assessments = [
        a
        for a in Assessment.objects.filter(
            teaching_assignment__classroom__school=school,
            teaching_assignment__classroom__academic_year=year,
            title__icontains=q.strip(),
            opens_at__isnull=False,
        )
        .select_related("teaching_assignment__subject", "teaching_assignment__classroom")
        .prefetch_related("proctors")
        .order_by("id")
        if is_examined(a.teaching_assignment)
    ]
    numbers = session_numbers(_local(a.opens_at).time() for a in assessments if a.scheduled_by_id)

    # Per kelas-mapel hari itu: yang terbit, atau draf jadwal panitia jika belum ada yang terbit.
    todays = {}
    for a in assessments:
        if _local(a.opens_at).date() == date and (a.is_published or a.scheduled_by_id):
            ta = a.teaching_assignment
            todays.setdefault((ta.classroom_id, ta.subject_id), []).append(a)
    chosen = []
    for items in todays.values():
        published = [a for a in items if a.is_published]
        chosen += published or items

    classroom_ids = {a.teaching_assignment.classroom_id for a in chosen}
    roster = {}
    for student in (
        User.objects.filter(role=Role.STUDENT, is_active=True, classroom_id__in=classroom_ids)
        .order_by("full_name")
        .values("id", "full_name", "nis", "username", "classroom_id")
    ):
        roster.setdefault(student.pop("classroom_id"), []).append(student)
    # Per (asesmen, siswa): dikumpulkan jika salah satu percobaannya dikumpulkan.
    attempts = {
        (row["assessment_id"], row["student_id"]): bool(row["submitted"])
        for row in Attempt.objects.filter(assessment__in=chosen)
        .values("assessment_id", "student_id")
        .annotate(submitted=Count("pk", filter=Q(submitted_at__isnull=False)))
        .order_by()
    }

    now = timezone.now()
    sessions = {}
    for a in chosen:
        ta = a.teaching_assignment
        opens = _local(a.opens_at).time()
        session = sessions.setdefault(
            opens, {"number": numbers.get(opens), "time": _hhmm(opens), "rooms": []}
        )
        students = []
        for student in roster.get(ta.classroom_id, []):
            state = attempts.get((a.id, student["id"]))
            status = "absent" if state is None else "submitted" if state else "in_progress"
            students.append({**student, "status": status})
        session["rooms"].append(room_data(a, students, started=a.opens_at <= now))
    result = []
    for opens in sorted(sessions):
        session = sessions[opens]
        session["rooms"].sort(key=lambda r: (r["classroom"]["name"], r["subject"]["name"]))
        result.append(session)
    return {
        "date": date,
        "academic_year": year,
        "years": years_of(school),
        "q": q,
        "exam_name": exam_name([a.title for a in chosen]),
        "sessions": result,
        "teachers": [{"id": t.id, "full_name": t.full_name, "nip": t.nip} for t in proctor_options(school)],
    }
