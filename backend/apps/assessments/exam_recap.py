"""Rekap panitia ujian (admin), baca saja:

- `question_collection`: guru mana yang sudah / belum menyiapkan soal asesmen (mis. SAS) untuk
  setiap kelas-mapel yang ia ampu.
- `participation`: siswa yang ikut / tidak ikut setiap asesmen terbit.
- `remedial_list`: siswa yang wajib remedial per kelas (lembar tempel di lab).

Kedua rekap disaring dengan kata di judul asesmen (`q`, mis. "SAS"; huruf besar/kecil diabaikan) dan
hanya memuat kelas di satu tahun ajaran (bawaan = tahun ajaran terbaru sekolah itu).
"""

from django.db.models import Count, Q
from django.utils import timezone

from apps.academics.models import TeachingAssignment
from apps.academics.promotion import latest_academic_year
from apps.accounts.models import Role, User
from apps.school_settings.services import SettingReader

from .models import Assessment, Attempt
from .results import REMEDIAL, final_result, max_score_of

# Status pengumpulan soal satu kelas-mapel, dari yang paling siap.
READY = "ready"  # ada asesmen dengan soal & semua kuncinya lengkap
NO_KEY = "no_key"  # sudah ada soal, tetapi sebagian belum punya kunci jawaban
EMPTY = "empty"  # asesmen sudah dibuat, soalnya belum ada
MISSING = "missing"  # belum ada asesmen sama sekali
STATUS_ORDER = [READY, NO_KEY, EMPTY, MISSING]


def years_of(school):
    return list(
        school.classrooms.order_by("-academic_year").values_list("academic_year", flat=True).distinct()
    )


def _year(school, year):
    return year or latest_academic_year(school) or ""


def examined(school):
    """Fungsi (kelas-mapel) -> True jika mapel itu diujikan (pengaturan `ujian.diujikan`, bisa per mapel/
    kategori/kelas). Mapel yang dimatikan (mis. Bimbingan dan Konseling) tidak dihitung di rekap panitia."""
    reader = SettingReader(school)
    return lambda ta: bool(reader.get("ujian.diujikan", classroom=ta.classroom_id, subject=ta.subject_id))


def assessment_status(question_count, missing_keys):
    if not question_count:
        return EMPTY
    return NO_KEY if missing_keys else READY


def question_collection(school, year=None, q=""):
    """Satu baris per pengampu (guru-mapel-kelas). Tim pengampu memakai asesmen bersama, jadi asesmen
    buatan rekan setim ikut dihitung untuk semua guru tim (sama dengan aturan konten kelas-mapel)."""
    if school is None:  # Super Admin belum membuka sekolah
        return {"academic_year": "", "years": [], "q": q, "rows": []}
    year = _year(school, year)
    assignments = (
        TeachingAssignment.objects.filter(classroom__school=school, classroom__academic_year=year)
        .select_related("teacher", "subject", "classroom")
        .order_by("teacher__full_name", "classroom__name", "subject__name")
    )
    assessments = (
        Assessment.objects.filter(
            teaching_assignment__classroom__school=school, teaching_assignment__classroom__academic_year=year
        )
        .filter(title__icontains=q.strip())
        .select_related("teaching_assignment", "created_by")
        .prefetch_related("questions")
        .order_by("due_at", "id")
    )
    by_class_subject = {}
    for assessment in assessments:
        questions = list(assessment.questions.all())
        missing = sum(1 for question in questions if not question.has_answer_key)
        ta = assessment.teaching_assignment
        by_class_subject.setdefault((ta.classroom_id, ta.subject_id), []).append(
            {
                "id": assessment.id,
                "title": assessment.title,
                "question_count": len(questions),
                "missing_keys": missing,
                "status": assessment_status(len(questions), missing),
                "is_published": assessment.is_published,
                "due_at": assessment.due_at,
                "created_by": assessment.created_by.full_name if assessment.created_by else "",
            }
        )
    rows = []
    is_examined = examined(school)
    for ta in assignments:
        if not is_examined(ta):
            continue
        items = by_class_subject.get((ta.classroom_id, ta.subject_id), [])
        status = min((a["status"] for a in items), key=STATUS_ORDER.index, default=MISSING)
        rows.append(
            {
                "teaching_assignment": ta.id,
                "teacher": {"id": ta.teacher_id, "full_name": ta.teacher.full_name, "nip": ta.teacher.nip},
                "subject": {"id": ta.subject_id, "name": ta.subject.name},
                "classroom": {"id": ta.classroom_id, "name": ta.classroom.name, "grade": ta.classroom.grade},
                "status": status,
                "assessments": items,
            }
        )
    return {"academic_year": year, "years": years_of(school), "q": q, "rows": rows}


def participation(school, year=None, q=""):
    """Satu baris per asesmen TERBIT: jumlah siswa aktif kelasnya, yang sudah mengumpulkan, sedang
    mengerjakan (belum dikumpulkan), dan daftar siswa yang belum mulai sama sekali."""
    if school is None:
        return {"academic_year": "", "years": [], "q": q, "rows": []}
    year = _year(school, year)
    assessments = list(
        Assessment.objects.filter(
            is_published=True,
            teaching_assignment__classroom__school=school,
            teaching_assignment__classroom__academic_year=year,
            title__icontains=q.strip(),
        )
        .select_related("teaching_assignment__subject", "teaching_assignment__classroom")
        .order_by("due_at", "teaching_assignment__classroom__name", "id")
    )
    is_examined = examined(school)
    assessments = [a for a in assessments if is_examined(a.teaching_assignment)]
    classroom_ids = {a.teaching_assignment.classroom_id for a in assessments}
    students = {}
    for student in (
        User.objects.filter(role=Role.STUDENT, is_active=True, classroom_id__in=classroom_ids)
        .order_by("full_name")
        .values("id", "full_name", "nis", "classroom_id")
    ):
        students.setdefault(student.pop("classroom_id"), []).append(student)
    # Per (asesmen, siswa): sudah dikumpulkan jika SALAH SATU percobaannya dikumpulkan (termasuk remedial).
    done = {}
    for row in (
        Attempt.objects.filter(assessment__in=assessments)
        .values("assessment_id", "student_id")
        .annotate(submitted=Count("pk", filter=Q(submitted_at__isnull=False)))
        .order_by()
    ):
        done[(row["assessment_id"], row["student_id"])] = bool(row["submitted"])
    now = timezone.now()
    rows = []
    for assessment in assessments:
        ta = assessment.teaching_assignment
        roster = students.get(ta.classroom_id, [])
        submitted, in_progress, absent = [], [], []
        for student in roster:
            state = done.get((assessment.id, student["id"]))
            (absent if state is None else submitted if state else in_progress).append(student)
        rows.append(
            {
                "id": assessment.id,
                "title": assessment.title,
                "subject": {"id": ta.subject_id, "name": ta.subject.name},
                "classroom": {"id": ta.classroom_id, "name": ta.classroom.name, "grade": ta.classroom.grade},
                "opens_at": assessment.opens_at,
                "due_at": assessment.due_at,
                "is_past_due": assessment.due_at < now,
                "student_count": len(roster),
                "submitted": len(submitted),
                "in_progress": in_progress,
                "absent": absent,
            }
        )
    return {"academic_year": year, "years": years_of(school), "q": q, "rows": rows}


def remedial_list(school, year=None, q=""):
    """Daftar siswa yang WAJIB remedial (status remedial: di bawah KKM dan masih punya kesempatan) di
    asesmen terbit, untuk ditempel di lab. Satu baris per siswa berisi mapel-mapel remedialnya.
    `schedule` = jadwal remedial yang paling banyak dipakai (judul lembar), tiap mapel tetap membawa
    jadwalnya sendiri."""
    if school is None:
        return {"academic_year": "", "years": [], "q": q, "schedule": None, "rows": []}
    year = _year(school, year)
    assessments = list(
        Assessment.objects.filter(
            is_published=True,
            passing_score__isnull=False,
            remedial_attempts__gt=0,
            teaching_assignment__classroom__school=school,
            teaching_assignment__classroom__academic_year=year,
            title__icontains=q.strip(),
        )
        .select_related("teaching_assignment__subject", "teaching_assignment__classroom")
        .prefetch_related("questions")
        .order_by("teaching_assignment__classroom__name", "teaching_assignment__subject__name", "id")
    )
    is_examined = examined(school)
    assessments = [a for a in assessments if is_examined(a.teaching_assignment)]
    attempts = {}
    for attempt in Attempt.objects.filter(assessment__in=assessments, student__is_active=True):
        attempts.setdefault((attempt.assessment_id, attempt.student_id), []).append(attempt)
    by_assessment = {}
    for assessment_id, student_id in attempts:
        by_assessment.setdefault(assessment_id, []).append(student_id)
    students = {
        s["id"]: s
        for s in User.objects.filter(id__in={key[1] for key in attempts}).values(
            "id", "full_name", "nis", "username", "classroom_id"
        )
    }
    rows = {}
    schedules = {}
    for assessment in assessments:
        ta = assessment.teaching_assignment
        max_score = max_score_of(assessment)
        for student_id in by_assessment.get(assessment.id, []):
            student = students[student_id]
            if student["classroom_id"] != ta.classroom_id:
                continue  # sudah pindah kelas: tidak ditempel di daftar kelas lama
            result = final_result(assessment, attempts[(assessment.id, student_id)], max_score)
            if result["status"] != REMEDIAL:
                continue
            row = rows.setdefault(
                student_id,
                {
                    "student": {k: student[k] for k in ("id", "full_name", "nis", "username")},
                    "classroom": {
                        "id": ta.classroom_id,
                        "name": ta.classroom.name,
                        "grade": ta.classroom.grade,
                    },
                    "items": [],
                },
            )
            row["items"].append(
                {
                    "assessment": assessment.id,
                    "subject": ta.subject.name,
                    "score": result["final_score"],
                    "passing_score": assessment.passing_score,
                    "opens_at": assessment.remedial_opens_at,
                    "due_at": assessment.last_due_at,
                }
            )
            key = (assessment.remedial_opens_at, assessment.last_due_at)
            schedules[key] = schedules.get(key, 0) + 1
    ordered = sorted(rows.values(), key=lambda r: (r["classroom"]["name"], r["student"]["full_name"]))
    schedule = None
    if schedules:
        opens_at, due_at = max(schedules, key=schedules.get)
        schedule = {"opens_at": opens_at, "due_at": due_at}
    return {"academic_year": year, "years": years_of(school), "q": q, "schedule": schedule, "rows": ordered}
