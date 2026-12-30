"""Data Beranda Interaktif (pengaturan `tampilan.beranda` = "interaktif"), baca saja.

- Siswa & guru: agenda 7 hari (pelajaran dari jadwal aktif + tenggat tugas/asesmen) dan progres per mapel/kelas.
- Admin: pelajaran hari ini di setiap kelas + presensi hari ini.

Keadaan "sedang berlangsung" dihitung browser dari `server_time`, supaya jam perangkat yang salah tidak
memengaruhi hitung mundur.
"""

from collections import defaultdict
from datetime import datetime, time, timedelta

from django.db.models import Count, Q
from django.utils import timezone

from apps.academics.models import Classroom
from apps.academics.selectors import teaching_assignments_for, team_assignments_for
from apps.accounts.models import Role, User
from apps.assessments.models import Attempt
from apps.assessments.views import assessments_for
from apps.attendance.models import Attendance
from apps.attendance.services import STATUSES, rate
from apps.materials.progress import locks_for_request, progress_for_request, published_materials, sort_key
from apps.schedule.models import TeachingSession, TimetableEntry
from apps.schedule.services import _lesson_blocks
from apps.schedule.views import active_timetable
from apps.schools.context import active_school
from apps.tasks.models import Submission
from apps.tasks.selectors import tasks_for

from .services import current_academic_year
from .statistics import attendance_by_week, week_starts

AGENDA_DAYS = 7


def _day_range(first, days=1):
    """Awal hari `first` sampai awal hari setelah `days` hari (waktu sekolah)."""
    start = timezone.make_aware(datetime.combine(first, time.min))
    return start, timezone.make_aware(datetime.combine(first + timedelta(days=days), time.min))


def _lessons_by_date(school, assignments, dates):
    """{tanggal: [blok pelajaran]} dari jadwal aktif; blok = jam berurutan dengan pengampu yang sama."""
    timetable = active_timetable(school)
    if timetable is None:
        return None
    slots = defaultdict(list)
    for slot in timetable.slots.order_by("starts_at"):
        slots[slot.day].append(slot)
    entries = defaultdict(list)
    for entry in TimetableEntry.objects.filter(
        time_slot__timetable=timetable, teaching_assignment__in=assignments
    ).select_related(
        "time_slot",
        "teaching_assignment__subject",
        "teaching_assignment__classroom",
        "teaching_assignment__teacher",
    ):
        entries[entry.time_slot.day].append(entry)

    result = {}
    for day in dates:
        weekday = day.weekday()
        active = timetable.effective_from is None or day >= timetable.effective_from
        blocks = _lesson_blocks(slots[weekday], entries[weekday]) if active else []
        result[day] = sorted(blocks, key=lambda block: block["slots"][0].starts_at)
    return result


def _recorded_blocks(blocks, day):
    """Id blok (posisi di `blocks`) yang presensinya sudah diisi. Satu sesi berpresensi = satu blok, dari
    yang paling awal (aturan yang sama dengan Monitoring)."""
    start, end = _day_range(day)
    counts = defaultdict(int)
    for assignment_id in (
        TeachingSession.objects.filter(
            teaching_assignment__in={block["assignment"].id for block in blocks},
            starts_at__gte=start,
            starts_at__lt=end,
            attendances__isnull=False,
        )
        .distinct()
        .values_list("teaching_assignment_id", "id")
    ):
        counts[assignment_id[0]] += 1
    recorded = set()
    for index, block in enumerate(blocks):
        if counts[block["assignment"].id] > 0:
            counts[block["assignment"].id] -= 1
            recorded.add(index)
    return recorded


def _merge_lessons(blocks, recorded=frozenset()):
    """Kelas gabungan (guru) atau tim pengampu (siswa) pada jam yang sama = satu pelajaran."""
    merged = {}
    for index, block in enumerate(blocks):
        assignment, slots = block["assignment"], block["slots"]
        key = (slots[0].starts_at, slots[-1].ends_at, assignment.subject_id)
        lesson = merged.setdefault(
            key,
            {
                "starts_at": slots[0].starts_at,
                "ends_at": slots[-1].ends_at,
                "periods": [slot.period for slot in slots if slot.period is not None],
                "subject_name": assignment.subject.name,
                "teaching_assignment": assignment.id,
                "classrooms": [],
                "teachers": [],
                "recorded": True,
            },
        )
        if assignment.classroom.name not in lesson["classrooms"]:
            lesson["classrooms"].append(assignment.classroom.name)
        if assignment.teacher.full_name not in lesson["teachers"]:
            lesson["teachers"].append(assignment.teacher.full_name)
        lesson["recorded"] = lesson["recorded"] and index in recorded
    return list(merged.values())


def _deadline(kind, item, at, opens=False, done=False):
    assignment = item.teaching_assignment
    return {
        "kind": kind,
        "id": item.id,
        "title": item.title,
        "subject_name": assignment.subject.name,
        "classroom_name": assignment.classroom.name,
        "at": at,
        "opens": opens,  # True = jam ujian DIBUKA, bukan tenggat
        "done": done,
    }


def _agenda(user, school, today, done_tasks=frozenset(), done_assessments=frozenset(), locks=None):
    """7 hari mulai hari ini: pelajaran + tenggat. Konten yang masih terkunci bagi siswa dilewati."""
    dates = [today + timedelta(days=n) for n in range(AGENDA_DAYS)]
    start, end = _day_range(today, AGENDA_DAYS)
    locks = locks or {"tasks": {}, "assessments": {}}
    lessons = _lessons_by_date(school, teaching_assignments_for(user, school), dates)
    related = ("teaching_assignment__subject", "teaching_assignment__classroom")

    deadlines = defaultdict(list)
    tasks = tasks_for(user, school).filter(is_published=True, due_at__gte=start, due_at__lt=end)
    for task in tasks.select_related(*related):
        if task.id not in locks["tasks"]:
            day = timezone.localtime(task.due_at).date()
            deadlines[day].append(_deadline("task", task, task.due_at, done=task.id in done_tasks))
    # Asesmen berjadwal tampil di hari DIBUKA (hari ujian); tanpa jadwal di hari tenggatnya.
    in_range = Q(opens_at__gte=start, opens_at__lt=end) | Q(
        opens_at__isnull=True, due_at__gte=start, due_at__lt=end
    )
    for item in assessments_for(user, school).filter(in_range, is_published=True).select_related(*related):
        if item.id not in locks["assessments"]:
            at = item.opens_at or item.due_at
            deadlines[timezone.localtime(at).date()].append(
                _deadline("assessment", item, at, opens=bool(item.opens_at), done=item.id in done_assessments)
            )

    days = []
    for day in dates:
        blocks = lessons[day] if lessons else []
        recorded = _recorded_blocks(blocks, day) if user.role == Role.TEACHER and day == today else set()
        days.append(
            {
                "date": day,
                "lessons": _merge_lessons(blocks, recorded),
                "deadlines": sorted(deadlines[day], key=lambda item: item["at"]),
            }
        )
    return {"has_timetable": lessons is not None, "days": days}


def _subject_progress(request, assignments):
    """Progres materi per mapel (tim pengampu = satu jalur): jumlah tuntas dan materi berikutnya."""
    subjects = {}
    for assignment in assignments:
        subjects.setdefault(
            assignment.subject_id,
            {
                "teaching_assignment": assignment.id,
                "subject_name": assignment.subject.name,
                "total": 0,
                "done": 0,
                "next": None,
            },
        )
    subject_of = {assignment.id: assignment.subject_id for assignment in assignments}
    progress = progress_for_request(request)
    for material in sorted(published_materials(subject_of), key=sort_key):
        row, state = subjects[subject_of[material.teaching_assignment_id]], progress[material.id]
        row["total"] += 1
        if state["completed"]:
            row["done"] += 1
        elif row["next"] is None and not state["locked"]:
            row["next"] = {
                "id": material.id,
                "title": material.title,
                "material_type": material.material_type,
                "opened": state["opened"],
            }
    return list(subjects.values())


def _attendance_counts(records):
    return records.aggregate(**{status: Count("id", filter=Q(status=status)) for status in STATUSES})


def student_live(request, school, today):
    user = request.user
    start, end = _day_range(today)
    now = timezone.now()
    assignments = list(
        teaching_assignments_for(user, school).select_related("subject").order_by("subject__name", "id")
    )
    submissions = Submission.objects.filter(student=user)
    attempts = Attempt.objects.filter(student=user, submitted_at__isnull=False)
    done_assessments = set(attempts.values_list("assessment_id", flat=True))
    locks = locks_for_request(request)
    # Asesmen yang bisa dikerjakan SEKARANG.
    open_now = (
        assessments_for(user, school)
        .filter(Q(opens_at__isnull=True) | Q(opens_at__lte=now), due_at__gte=now)
        .exclude(id__in=done_assessments)
        .select_related("teaching_assignment__subject", "teaching_assignment__classroom")
        .order_by("due_at")
    )
    counts = _attendance_counts(
        Attendance.objects.filter(student=user, session__teaching_assignment__in=assignments)
    )
    return {
        **_agenda(
            user, school, today, set(submissions.values_list("task_id", flat=True)), done_assessments, locks
        ),
        "subjects": _subject_progress(request, assignments),
        "open_assessments": [
            _deadline("assessment", item, item.due_at)
            for item in open_now
            if item.id not in locks["assessments"]
        ],
        "locked_tasks": list(locks["tasks"]),
        "done_today": submissions.filter(submitted_at__gte=start, submitted_at__lt=end).count()
        + attempts.filter(submitted_at__gte=start, submitted_at__lt=end).count(),
        "attendance_rate": rate(counts),
    }


def teacher_live(request, school, today):
    user = request.user
    # Pengumpulan tugas per kelas-mapel (tugas seluruh tim), untuk bilah kemajuan di kartu kelas.
    mine = list(teaching_assignments_for(user, school).select_related("classroom"))
    group_of = {
        a.id: (a.classroom_id, a.subject_id)
        for a in team_assignments_for(user, school).only("id", "classroom_id", "subject_id")
    }
    task_counts, submitted = defaultdict(int), defaultdict(int)
    tasks = tasks_for(user, school).filter(is_published=True)
    for task_id, assignment_id in tasks.values_list("id", "teaching_assignment_id"):
        task_counts[group_of[assignment_id]] += 1
    # Hanya siswa yang masih di kelas itu dan aktif, agar persentase tidak melebihi 100.
    for assignment_id, classroom_id, student_classroom in Submission.objects.filter(
        task__in=tasks, student__is_active=True
    ).values_list(
        "task__teaching_assignment_id", "task__teaching_assignment__classroom_id", "student__classroom_id"
    ):
        if classroom_id == student_classroom:
            submitted[group_of[assignment_id]] += 1
    students = dict(
        User.objects.filter(role=Role.STUDENT, is_active=True, classroom__in={a.classroom_id for a in mine})
        .values("classroom_id")
        .annotate(total=Count("id"))
        .order_by("classroom_id")
        .values_list("classroom_id", "total")
    )
    classes = {}
    for a in mine:
        group = (a.classroom_id, a.subject_id)
        classes[a.id] = {
            "tasks": task_counts[group],
            "submitted": submitted[group],
            "expected": task_counts[group] * students.get(a.classroom_id, 0),
        }
    return {**_agenda(user, school, today), "classes": classes}


def admin_live(request, school, today):
    if school is None:
        return {"has_timetable": False, "classrooms": [], "attendance_today": None, "attendance_by_week": []}
    assignments = teaching_assignments_for(request.user, school)
    lessons = _lessons_by_date(school, assignments, [today])
    blocks = lessons[today] if lessons else []
    recorded = _recorded_blocks(blocks, today)
    by_classroom = defaultdict(list)
    for index, block in enumerate(blocks):
        by_classroom[block["assignment"].classroom_id].append((block, index in recorded))
    classrooms = Classroom.objects.filter(school=school, academic_year=current_academic_year(school))
    start, end = _day_range(today)
    records = Attendance.objects.filter(
        session__teaching_assignment__classroom__school=school,
        session__starts_at__gte=start,
        session__starts_at__lt=end,
    )
    counts = _attendance_counts(records)
    return {
        "has_timetable": lessons is not None,
        "classrooms": [
            {
                "id": classroom.id,
                "name": classroom.name,
                "grade": classroom.grade,
                "lessons": [
                    {
                        "starts_at": block["slots"][0].starts_at,
                        "ends_at": block["slots"][-1].ends_at,
                        "subject_name": block["assignment"].subject.name,
                        "teacher_name": block["assignment"].teacher.full_name,
                        "recorded": is_recorded,
                    }
                    for block, is_recorded in by_classroom[classroom.id]
                ],
            }
            for classroom in classrooms.order_by("grade", "name")
        ],
        "attendance_today": {"counts": counts, "rate": rate(counts)},
        "attendance_by_week": attendance_by_week(school, week_starts(today)),
    }


def live_dashboard(request):
    school = active_school(request)
    build = {Role.STUDENT: student_live, Role.TEACHER: teacher_live}.get(request.user.role, admin_live)
    today = timezone.localdate()
    return {"server_time": timezone.now(), "today": today, **build(request, school, today)}
