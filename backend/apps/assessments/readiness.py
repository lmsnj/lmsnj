"""Kesiapan Ujian (panitia, baca saja): pada satu TANGGAL, apakah setiap kelas siap ujian?

Satu baris per kelas-mapel yang ujian di tanggal itu:
- yang memang dijadwalkan panitia hari itu (mapel itu dijadwalkan untuk tingkat kelasnya), atau
- yang punya asesmen (draf/terbit) dengan hari dibuka = tanggal itu. Draf tanpa jam dibuka yang hanya bertenggat
  hari itu tidak dihitung, kecuali kelas-mapelnya memang ujian (tetap tampil sebagai draf).

Masalah yang ditandai (`issues`):
- `missing`: tidak ada asesmen TERBIT -> siswa tidak melihat apa pun
- `multiple`: lebih dari satu asesmen terbit -> siswa melihat lebih dari satu (biasanya hasil salin)
- `no_questions` / `no_key`: asesmen terbit tanpa soal / ada soal tanpa kunci
- `time`: jam dibuka tidak sama dengan SESI kelas itu. Sesi = jam buka yang paling sering di jadwal panitia
  kelas itu (panitia biasanya memberi tiap kelas sesi tetap, mis. X TPTL selalu 10.30).

Disaring kata judul (`q`, mis. "SAS") dan tahun ajaran (bawaan terbaru), sama dengan rekap panitia lain.
"""

from collections import Counter

from django.db.models import Count, Q
from django.utils import timezone

from apps.academics.models import TeachingAssignment
from apps.accounts.models import Role, User

from .exam_recap import _year, examined, years_of
from .models import Assessment, Attempt

# Sesi kelas dianggap tetap jika minimal sekian bagian jadwal panitia kelas itu memakai jam yang sama.
SESSION_SHARE = 0.8


def session_of(times):
    """Jam sesi tetap dari daftar jam buka (time). None jika kosong atau tidak seragam."""
    if not times:
        return None
    slot, count = Counter(times).most_common(1)[0]
    return slot if count / len(times) >= SESSION_SHARE else None


def _local(dt):
    return timezone.localtime(dt) if dt else None


def _day(assessment):
    moment = assessment.opens_at or assessment.due_at
    return _local(moment).date()


def row_issues(published, session):
    """Kode masalah satu kelas-mapel dari ringkasan asesmen terbitnya (fungsi murni)."""
    if not published:
        return ["missing"]
    issues = []
    if len(published) > 1:
        issues.append("multiple")
    if any(not a["question_count"] for a in published):
        issues.append("no_questions")
    if any(a["missing_keys"] for a in published):
        issues.append("no_key")
    if session and any(a["opens_time"] and a["opens_time"] != session for a in published):
        issues.append("time")
    return issues


def exam_readiness(school, date, year=None, q=""):
    empty = {"date": date, "academic_year": "", "years": [], "q": q, "rows": []}
    if school is None:  # Super Admin belum membuka sekolah
        return empty
    year = _year(school, year)
    is_examined = examined(school)
    assessments = list(
        Assessment.objects.filter(
            teaching_assignment__classroom__school=school,
            teaching_assignment__classroom__academic_year=year,
            title__icontains=q.strip(),
        )
        .select_related("teaching_assignment__subject", "teaching_assignment__classroom")
        .prefetch_related("questions")
        .order_by("id")
    )
    # Mapel yang tidak diujikan (ujian.diujikan mati, mis. BK) tidak ikut dihitung.
    assessments = [a for a in assessments if is_examined(a.teaching_assignment)]

    # Sesi tiap kelas & mapel yang dijadwalkan panitia hari itu per tingkat.
    panitia_times, planned = {}, set()
    for a in assessments:
        ta = a.teaching_assignment
        if a.scheduled_by_id and a.opens_at:
            panitia_times.setdefault(ta.classroom_id, []).append(_local(a.opens_at).time())
            if _day(a) == date:
                planned.add((ta.subject_id, ta.classroom.grade))
    sessions = {cid: session_of(times) for cid, times in panitia_times.items()}

    todays = [a for a in assessments if _day(a) == date]
    rows = {}

    def row_for(classroom, subject):
        key = (classroom.id, subject.id)
        if key not in rows:
            rows[key] = {
                "classroom": {"id": classroom.id, "name": classroom.name, "grade": classroom.grade},
                "subject": {"id": subject.id, "name": subject.name},
                "assessments": [],
            }
        return rows[key]

    # Kelas-mapel yang semestinya ujian (mapel dijadwalkan panitia untuk tingkatnya) walau belum punya asesmen.
    for ta in TeachingAssignment.objects.filter(
        classroom__school=school, classroom__academic_year=year
    ).select_related("subject", "classroom"):
        if (ta.subject_id, ta.classroom.grade) in planned and is_examined(ta):
            row_for(ta.classroom, ta.subject)

    attempts = {
        row["assessment_id"]: row
        for row in Attempt.objects.filter(assessment__in=todays)
        .values("assessment_id")
        .annotate(
            started=Count("student", distinct=True),
            submitted=Count("student", filter=Q(submitted_at__isnull=False), distinct=True),
        )
        .order_by()
    }
    # Draf guru tanpa jam dibuka yang hanya kebetulan bertenggat hari ini (mis. disiapkan untuk ujian lain) bukan
    # tanda ujian; tanpa ini kelas-mapelnya muncul "belum ada asesmen terbit". Ia tetap tampil jika barisnya ada.
    for a in todays:
        if a.is_published or a.opens_at:
            row_for(a.teaching_assignment.classroom, a.teaching_assignment.subject)
    for a in todays:
        ta = a.teaching_assignment
        if (ta.classroom_id, ta.subject_id) not in rows:
            continue
        questions = list(a.questions.all())
        counts = attempts.get(a.id, {})
        opens = _local(a.opens_at)
        row_for(ta.classroom, ta.subject)["assessments"].append(
            {
                "id": a.id,
                "title": a.title,
                "is_published": a.is_published,
                "scheduled": a.scheduled_by_id is not None,
                "opens_at": a.opens_at,
                "due_at": a.due_at,
                "opens_time": opens.time() if opens else None,
                "duration_minutes": a.duration_minutes,
                "question_count": len(questions),
                "missing_keys": sum(1 for question in questions if not question.has_answer_key),
                "exam_event": a.exam_event_id is not None,
                "started": counts.get("started", 0),
                "submitted": counts.get("submitted", 0),
            }
        )

    students = dict(
        User.objects.filter(role=Role.STUDENT, is_active=True, classroom_id__in={k[0] for k in rows})
        .values("classroom_id")
        .annotate(n=Count("pk"))
        .order_by()
        .values_list("classroom_id", "n")
    )
    result = []
    for (classroom_id, _), row in rows.items():
        session = sessions.get(classroom_id)
        published = [a for a in row["assessments"] if a["is_published"]]
        row["issues"] = row_issues(published, session)
        row["session"] = session.strftime("%H.%M") if session else None
        row["students"] = students.get(classroom_id, 0)
        for a in row["assessments"]:
            a["opens_time"] = a["opens_time"].strftime("%H.%M") if a["opens_time"] else None
        result.append(row)
    result.sort(key=lambda r: (r["session"] or "99", r["classroom"]["name"], r["subject"]["name"]))
    return {"date": date, "academic_year": year, "years": years_of(school), "q": q, "rows": result}
