"""Perhitungan Monitoring: hanya MEMBACA data yang sudah ada (jadwal, pengampu, presensi, materi,
tugas, asesmen, penilaian langsung, kuis QR) ditambah ActivityLog.

Istilah:
- pertemuan terjadwal = satu blok jam berurutan satu pengampu di jadwal aktif (sama dengan "Buat
  sesi dari jadwal" & Beranda). Sekolah tanpa jadwal aktif: pertemuan = sesi mengajar yang dibuat.
- pertemuan tercatat = ada sesi mengajar pengampu itu di tanggal itu yang presensinya sudah diisi.
- Konten (materi, tugas, ...) dihitung untuk guru PEMBUATNYA, di kelas-mapel yang sedang disaring
  (tim pengampu ikut terhitung).
"""

from collections import Counter, defaultdict
from datetime import timedelta

from django.db.models import Count, Exists, Max, OuterRef, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.academics.models import Classroom, TeachingAssignment
from apps.accounts.models import Role, User
from apps.assessments.models import Assessment, Attempt
from apps.assessments.results import percentage
from apps.attendance import services as attendance_services
from apps.attendance.models import Attendance
from apps.dashboard.services import current_academic_year
from apps.grading.models import EntryStatus, GradeActivity, GradeEntry
from apps.materials.models import Material
from apps.qr_quiz.models import QuizSession
from apps.schedule.models import TeachingSession, Timetable, TimetableEntry

# Fungsi pengelompokan jam yang sama dengan "Buat sesi dari jadwal", agar hitungan pertemuan sama.
from apps.schedule.services import _lesson_blocks
from apps.school_settings.services import SettingReader
from apps.tasks.models import Submission, Task

from . import scores
from .models import ActivityLog
from .periods import weeks_in

COUNTED = ("materi", "tugas", "nilai", "kuis")
TREND_WEEKS = 8
STALE_GRADE_DAYS = 30
LIST_LIMIT = 100


# --- Cakupan data ---


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_filters(params):
    return {
        "major": (params.get("major") or "").strip(),
        "category": _int(params.get("category")),
        "classroom": _int(params.get("classroom")),
        "teacher": _int(params.get("teacher")),
    }


def scoped_assignments(school, filters):
    """Pengampu tahun ajaran aktif sekolah ini, sesuai penyaring jurusan/kategori/kelas/guru."""
    year = current_academic_year(school)
    rows = TeachingAssignment.objects.filter(classroom__school=school, classroom__academic_year=year)
    if filters.get("major"):
        rows = rows.filter(classroom__major=filters["major"])
    if filters.get("category"):
        rows = rows.filter(subject__learning_profile__category_id=filters["category"])
    if filters.get("classroom"):
        rows = rows.filter(classroom_id=filters["classroom"])
    if filters.get("teacher"):
        rows = rows.filter(teacher_id=filters["teacher"])
    return list(
        rows.select_related("teacher", "subject", "classroom").order_by(
            "teacher__full_name", "subject__name", "classroom__name"
        )
    )


def team_ids(assignments):
    """Id semua pengampu di kelas-mapel yang sama (tim), karena konten dipakai bersama tim."""
    pairs = {(a.classroom_id, a.subject_id) for a in assignments}
    if not pairs:
        return []
    candidates = TeachingAssignment.objects.filter(
        classroom_id__in={c for c, _ in pairs}, subject_id__in={s for _, s in pairs}
    ).values_list("id", "classroom_id", "subject_id")
    return [pk for pk, classroom, subject in candidates if (classroom, subject) in pairs]


def is_filtered(filters):
    return any(filters.values())


# --- Pertemuan terjadwal vs presensi ---


def _local_date(moment):
    return timezone.localtime(moment).date()


# Menit per JP untuk sekolah tanpa jadwal aktif (JP dihitung dari durasi sesi).
MINUTES_PER_JP = 45


def session_jp(minutes):
    return max(1, round(minutes / MINUTES_PER_JP))


def meeting_stats(school, assignments, date_from, date_to):
    """Pertemuan & JP terjadwal vs tercatat per pengampu.

    Mengembalikan {"has_timetable", "timetable_assignments" (id pengampu yang ada di jadwal),
    "by_assignment": {id: {"scheduled", "recorded", "days": set(tanggal)}},
    "jp": {id pengampu: {kunci jam: [bobot JP, tercatat?]}}, "weekly_slots": {id: set(id jam)},
    "by_day": {tanggal: [terjadwal, tercatat]}, "missing": [(id pengampu, tanggal)]}.

    Kunci jam JP = (tanggal, id jam pelajaran), jadi kelas gabungan (guru sama, jam sama, beberapa
    kelas) cukup dihitung sekali saat digabung per guru (`teacher_jp`). Tanpa jadwal: satu sesi =
    durasi / 45 menit JP.
    """
    ids = [a.id for a in assignments]
    today = timezone.localdate()
    stats = defaultdict(lambda: {"scheduled": 0, "recorded": 0, "days": set()})
    jp = defaultdict(dict)
    by_day = defaultdict(lambda: [0, 0])
    missing = []

    # Sesi di periode: {(pengampu, tanggal): [jumlah sesi, jumlah yang presensinya diisi]}
    sessions = defaultdict(lambda: [0, 0])
    session_rows = list(
        TeachingSession.objects.filter(
            teaching_assignment_id__in=ids, starts_at__date__gte=date_from, starts_at__date__lte=date_to
        )
        .annotate(recorded=Exists(Attendance.objects.filter(session=OuterRef("pk"))))
        .values_list("id", "teaching_assignment_id", "starts_at", "duration_minutes", "recorded")
    )
    for _pk, assignment_id, starts_at, _minutes, recorded in session_rows:
        cell = sessions[(assignment_id, _local_date(starts_at))]
        cell[0] += 1
        cell[1] += int(recorded)

    timetable = Timetable.objects.filter(school=school, is_active=True).first()
    if timetable is None:
        # Tanpa jadwal: target = sesi yang sudah dibuat guru (yang belum lewat tidak dihitung).
        for (assignment_id, day), (count, recorded) in sessions.items():
            if day > today:
                continue
            stats[assignment_id]["scheduled"] += count
            stats[assignment_id]["recorded"] += recorded
            stats[assignment_id]["days"].add(day)
            by_day[day][0] += count
            by_day[day][1] += recorded
            if recorded < count and day < today:
                missing.extend([(assignment_id, day)] * (count - recorded))
        for pk, assignment_id, starts_at, minutes, recorded in session_rows:
            if _local_date(starts_at) <= today:
                jp[assignment_id][("sesi", pk)] = [session_jp(minutes), bool(recorded)]
        return {
            "has_timetable": False,
            "timetable_assignments": set(),
            "by_assignment": stats,
            "jp": jp,
            "weekly_slots": {},
            "by_day": by_day,
            "missing": missing,
        }

    slots_by_day = defaultdict(list)
    for slot in timetable.slots.order_by("starts_at"):
        slots_by_day[slot.day].append(slot)
    entries = TimetableEntry.objects.filter(
        time_slot__timetable=timetable, teaching_assignment_id__in=ids
    ).select_related("time_slot", "teaching_assignment")
    entries_by_day = defaultdict(list)
    weekly_slots = defaultdict(set)
    for entry in entries:
        entries_by_day[entry.time_slot.day].append(entry)
        weekly_slots[entry.teaching_assignment_id].add(entry.time_slot_id)

    planned = defaultdict(list)  # (pengampu, tanggal) -> [blok berisi jam], urut jam mulai
    now = timezone.localtime().time()
    day = max(date_from, timetable.effective_from)
    while day <= min(date_to, today):
        for block in _lesson_blocks(slots_by_day[day.weekday()], entries_by_day[day.weekday()]):
            # Pelajaran hari ini yang belum dimulai belum menjadi target.
            if day == today and block["slots"][0].starts_at > now:
                continue
            planned[(block["assignment"].id, day)].append(block["slots"])
        day += timedelta(days=1)

    for (assignment_id, day), blocks in planned.items():
        count = len(blocks)
        recorded = min(count, sessions[(assignment_id, day)][1])
        stats[assignment_id]["scheduled"] += count
        stats[assignment_id]["recorded"] += recorded
        stats[assignment_id]["days"].add(day)
        by_day[day][0] += count
        by_day[day][1] += recorded
        if recorded < count and day < today:
            missing.extend([(assignment_id, day)] * (count - recorded))
        # Sesi berpresensi dipasangkan ke blok paling awal hari itu.
        for index, slots in enumerate(sorted(blocks, key=lambda b: b[0].starts_at)):
            for slot in slots:
                jp[assignment_id][(day, slot.pk)] = [1, index < recorded]
    return {
        "has_timetable": True,
        "timetable_assignments": set(weekly_slots),
        "by_assignment": stats,
        "jp": jp,
        "weekly_slots": weekly_slots,
        "by_day": by_day,
        "missing": missing,
    }


def teacher_jp(meetings, assignments, weeks):
    """JP satu guru: {"scheduled", "recorded", "rate", "weekly", "official"}.

    `weekly` = JP per pekan resmi (Distribusi JP, `weekly_hours`), atau jumlah jam di jadwal mingguan
    jika belum diisi; `official` = weekly x jumlah pekan periode (pembanding)."""
    merged = {}
    for assignment in assignments:
        for key, (weight, recorded) in meetings["jp"].get(assignment.id, {}).items():
            old = merged.get(key)
            merged[key] = [weight, recorded or (old is not None and old[1])]
    scheduled = sum(weight for weight, _ in merged.values())
    recorded = sum(weight for weight, done in merged.values() if done)
    hours = [a.weekly_hours for a in assignments if a.weekly_hours]
    if hours:
        weekly, source = sum(hours), "distribusi"
    else:
        slots = (
            set().union(*(meetings["weekly_slots"].get(a.id, set()) for a in assignments))
            if assignments
            else set()
        )
        weekly, source = (len(slots) or None), "jadwal"
    return {
        "scheduled": scheduled,
        "recorded": recorded,
        "rate": round(recorded / scheduled * 100, 1) if scheduled else None,
        "weekly": weekly,
        "weekly_source": source if weekly else None,
        "official": round(weekly * weeks, 1) if weekly else None,
    }


# --- Konten & aktivitas ---


def _date_range(field, date_from, date_to):
    return {f"{field}__date__gte": date_from, f"{field}__date__lte": date_to}


def counted_sources(scope_ids):
    """Sumber setiap indikator hitungan: [(queryset, kolom guru, kolom waktu, hitung distinct)]."""
    return {
        "materi": [
            (Material.objects.filter(teaching_assignment_id__in=scope_ids), "created_by", "created_at", "id")
        ],
        "tugas": [
            (Task.objects.filter(teaching_assignment_id__in=scope_ids), "created_by", "created_at", "id")
        ],
        "nilai": [
            (
                GradeActivity.objects.filter(teaching_assignment_id__in=scope_ids),
                "created_by",
                "created_at",
                "id",
            ),
            # Tugas yang dinilai: satu tugas dihitung sekali walau banyak pengumpulan dinilai.
            (
                Submission.objects.filter(task__teaching_assignment_id__in=scope_ids, score__isnull=False),
                "graded_by",
                "graded_at",
                "task",
            ),
        ],
        "kuis": [
            (
                Assessment.objects.filter(teaching_assignment_id__in=scope_ids),
                "created_by",
                "created_at",
                "id",
            ),
            (
                QuizSession.objects.filter(teaching_assignment_id__in=scope_ids),
                "created_by",
                "finished_at",
                "id",
            ),
        ],
    }


def content_counts(scope_ids, date_from, date_to):
    """{kode indikator: {id guru: jumlah}} dalam periode."""
    result = {}
    for code, sources in counted_sources(scope_ids).items():
        totals = Counter()
        for queryset, user_field, time_field, distinct in sources:
            rows = (
                queryset.filter(**_date_range(time_field, date_from, date_to))
                .values(user_field)
                .annotate(n=Count(distinct, distinct=True))
                .order_by(user_field)
            )
            for row in rows:
                if row[user_field] is not None:
                    totals[row[user_field]] += row["n"]
        result[code] = totals
    return result


def event_sources(school):
    """Semua jejak aktivitas guru/siswa di sekolah ini: [(queryset, kolom akun, kolom waktu)]."""
    in_school = {"teaching_assignment__classroom__school": school}
    return [
        (ActivityLog.objects.filter(Q(school=school) | Q(school__isnull=True)), "user", "created_at"),
        (Material.objects.filter(**in_school), "created_by", "created_at"),
        (Task.objects.filter(**in_school), "created_by", "created_at"),
        (Assessment.objects.filter(**in_school), "created_by", "created_at"),
        (GradeActivity.objects.filter(**in_school), "created_by", "created_at"),
        (QuizSession.objects.filter(**in_school), "created_by", "finished_at"),
        (
            Submission.objects.filter(task__teaching_assignment__classroom__school=school),
            "graded_by",
            "graded_at",
        ),
        (
            Attendance.objects.filter(session__teaching_assignment__classroom__school=school),
            "recorded_by",
            "updated_at",
        ),
    ]


def active_days(school, user_ids, date_from, date_to):
    """{id akun: set(tanggal)} hari yang ada aktivitas."""
    days = defaultdict(set)
    for queryset, user_field, time_field in event_sources(school):
        rows = (
            queryset.filter(**{f"{user_field}__in": user_ids}, **_date_range(time_field, date_from, date_to))
            .annotate(day=TruncDate(time_field))
            .values_list(user_field, "day")
            .order_by()
            .distinct()
        )
        for user_id, day in rows:
            days[user_id].add(day)
    return days


def last_activity(school, user_ids):
    """{id akun: waktu aktivitas terakhir} (sepanjang waktu)."""
    latest = {}
    for queryset, user_field, time_field in event_sources(school):
        rows = (
            queryset.filter(**{f"{user_field}__in": user_ids, f"{time_field}__isnull": False})
            .values(user_field)
            .annotate(last=Max(time_field))
            .order_by(user_field)
        )
        for row in rows:
            user_id, moment = row[user_field], row["last"]
            if moment and (user_id not in latest or moment > latest[user_id]):
                latest[user_id] = moment
    return latest


# --- Progres guru ---


def _settings(school):
    reader = SettingReader(school)
    return {
        "reader": reader,
        "indicators": scores.normalize_indicators(reader.get("monitoring.indikator_guru")),
        "bands": reader.get("monitoring.ambang_status"),
    }


def school_teachers(school):
    return User.objects.filter(schools=school, role=Role.TEACHER, is_active=True).order_by("full_name")


def _assignment_label(assignment):
    return f"{assignment.subject.name} – {assignment.classroom.name}"


def teacher_progress(school, period, filters):
    """Progres setiap guru di periode: pertemuan, konten, skor, dan status."""
    config = _settings(school)
    date_from, date_to = period["date_from"], period["date_to"]
    assignments = scoped_assignments(school, filters)
    if is_filtered(filters):
        teachers = sorted({a.teacher for a in assignments}, key=lambda t: (t.full_name, t.pk))
    else:
        # Semua guru sekolah, termasuk yang belum punya kelas (statusnya kosong).
        teachers = {t.pk: t for t in school_teachers(school)}
        teachers.update({a.teacher_id: a.teacher for a in assignments})
        teachers = sorted(teachers.values(), key=lambda t: (t.full_name, t.pk))
    teacher_ids = [t.pk for t in teachers]

    meetings = meeting_stats(school, assignments, date_from, date_to)
    counts = content_counts(team_ids(assignments), date_from, date_to)
    days = active_days(school, teacher_ids, date_from, date_to)
    latest = last_activity(school, teacher_ids)
    weeks = weeks_in(date_from, date_to)

    by_teacher = defaultdict(list)
    for assignment in assignments:
        by_teacher[assignment.teacher_id].append(assignment)

    rows = []
    for teacher in teachers:
        own = by_teacher[teacher.pk]
        stats = [meetings["by_assignment"][a.id] for a in own]
        scheduled = sum(s["scheduled"] for s in stats)
        recorded = sum(s["recorded"] for s in stats)
        teaching_days = set().union(*(s["days"] for s in stats)) if stats else set()
        if meetings["has_timetable"]:
            classes = sum(1 for a in own if a.id in meetings["timetable_assignments"])
        else:
            classes = len(own)

        jp = teacher_jp(meetings, own, weeks)
        achieved = {
            "presensi": recorded,
            "aktivitas": len(days[teacher.pk] & teaching_days),
            "jp": jp["recorded"],
        }
        targets = {"presensi": scheduled, "aktivitas": len(teaching_days), "jp": jp["scheduled"]}
        for code in COUNTED:
            achieved[code] = counts[code].get(teacher.pk, 0)
        items = []
        for indicator in config["indicators"]:
            code = indicator["code"]
            if indicator["counted"]:
                target = round(indicator["target"] * classes * weeks, 2)
            else:
                target = targets[code]
            value = scores.rate(achieved[code], target)
            items.append(
                {
                    "code": code,
                    "label": indicator["label"],
                    "weight": indicator["weight"],
                    "achieved": achieved[code],
                    "target": target,
                    "rate": None if value is None else round(value * 100, 1),
                }
            )
        score = scores.score([(i["weight"], None if i["rate"] is None else i["rate"] / 100) for i in items])
        status = scores.status_for(score, config["bands"])
        rows.append(
            {
                "id": teacher.pk,
                "full_name": teacher.full_name,
                "nip": teacher.nip,
                "assignments": [_assignment_label(a) for a in own],
                "meetings_scheduled": scheduled,
                "meetings_recorded": recorded,
                "jp": jp,
                "counts": {code: achieved[code] for code in COUNTED},
                "active_days": len(days[teacher.pk]),
                "indicators": items,
                "last_activity": latest.get(teacher.pk),
                "score": score,
                "status": status,
                "status_level": scores.status_level(status, config["bands"]),
            }
        )
    return {
        "period": period,
        "indicators": config["indicators"],
        "bands": config["bands"],
        "has_timetable": meetings["has_timetable"],
        "teachers": rows,
    }


# --- Ringkasan sekolah ---


def _week_start(day):
    return day - timedelta(days=day.weekday())


def weekly_trend(school, assignments, date_to):
    """Tren 8 pekan terakhir s.d. pekan `date_to`: % presensi diisi, materi, penilaian, kuis."""
    last = _week_start(date_to)
    starts = [last - timedelta(weeks=n) for n in range(TREND_WEEKS - 1, -1, -1)]
    first = starts[0]
    meetings = meeting_stats(school, assignments, first, date_to)
    weeks = {start: {"scheduled": 0, "recorded": 0, **{code: 0 for code in COUNTED}} for start in starts}
    for day, (scheduled, recorded) in meetings["by_day"].items():
        week = weeks.get(_week_start(day))
        if week:
            week["scheduled"] += scheduled
            week["recorded"] += recorded
    for code, sources in counted_sources(team_ids(assignments)).items():
        for queryset, _user, time_field, distinct in sources:
            rows = (
                queryset.filter(**_date_range(time_field, first, date_to))
                .annotate(day=TruncDate(time_field))
                .values_list("day", distinct)
                .order_by()
                .distinct()
            )
            for day, _key in rows:
                week = weeks.get(_week_start(day))
                if week:
                    week[code] += 1
    return [
        {
            "week_start": start,
            **weeks[start],
            "attendance_rate": (
                round(weeks[start]["recorded"] / weeks[start]["scheduled"] * 100, 1)
                if weeks[start]["scheduled"]
                else None
            ),
        }
        for start in starts
    ]


def school_summary(school, period, filters):
    progress = teacher_progress(school, period, filters)
    rows = progress["teachers"]
    bands = progress["bands"]
    statuses = Counter(row["status"] for row in rows)
    scheduled = sum(row["meetings_scheduled"] for row in rows)
    recorded = sum(row["meetings_recorded"] for row in rows)
    jp_scheduled = sum(row["jp"]["scheduled"] for row in rows)
    jp_recorded = sum(row["jp"]["recorded"] for row in rows)
    assignments = scoped_assignments(school, filters)
    totals = {
        code: sum(values.values())
        for code, values in content_counts(
            team_ids(assignments), period["date_from"], period["date_to"]
        ).items()
    }
    return {
        "period": period,
        "has_timetable": progress["has_timetable"],
        "teacher_total": len(rows),
        "teacher_active": statuses.get(bands[0]["label"], 0) if bands else 0,
        "statuses": [{"label": band["label"], "count": statuses.get(band["label"], 0)} for band in bands]
        + [{"label": None, "count": statuses.get(None, 0)}],
        "meetings_scheduled": scheduled,
        "meetings_recorded": recorded,
        "attendance_filled_rate": round(recorded / scheduled * 100, 1) if scheduled else None,
        "jp_scheduled": jp_scheduled,
        "jp_recorded": jp_recorded,
        "jp_rate": round(jp_recorded / jp_scheduled * 100, 1) if jp_scheduled else None,
        "totals": totals,
        "trend": weekly_trend(school, assignments, period["date_to"]),
    }


# --- Rincian satu guru ---


def _event(moment, title, detail=""):
    return {"at": moment, "title": title, "detail": detail}


def teacher_history(school, teacher, date_from, date_to):
    """Riwayat aktivitas guru di periode, terbaru dulu (maks. LIST_LIMIT)."""
    events = []
    in_school = {"teaching_assignment__classroom__school": school}
    labels = dict(ActivityLog._meta.get_field("action").choices)
    logs = (
        ActivityLog.objects.filter(Q(school=school) | Q(school__isnull=True), user=teacher)
        .filter(**_date_range("created_at", date_from, date_to))
        .select_related("classroom", "subject")
    )
    for log in logs[:LIST_LIMIT]:
        place = " – ".join(x.name for x in (log.subject, log.classroom) if x)
        events.append(_event(log.created_at, labels.get(log.action, log.action), place))

    def add(queryset, time_field, title, describe):
        rows = queryset.filter(**_date_range(time_field, date_from, date_to)).order_by(f"-{time_field}")
        for row in rows[:LIST_LIMIT]:
            events.append(_event(getattr(row, time_field), title, describe(row)))

    def place(assignment):
        return _assignment_label(assignment)

    related = ("teaching_assignment__subject", "teaching_assignment__classroom")
    add(
        Material.objects.filter(created_by=teacher, **in_school).select_related(*related),
        "created_at",
        "Membuat materi",
        lambda m: f"{m.title} ({place(m.teaching_assignment)})",
    )
    add(
        Task.objects.filter(created_by=teacher, **in_school).select_related(*related),
        "created_at",
        "Memberi tugas",
        lambda t: f"{t.title} ({place(t.teaching_assignment)})",
    )
    add(
        Assessment.objects.filter(created_by=teacher, **in_school).select_related(*related),
        "created_at",
        "Membuat asesmen",
        lambda a: f"{a.title} ({place(a.teaching_assignment)})",
    )
    add(
        GradeActivity.objects.filter(created_by=teacher, **in_school).select_related(*related),
        "created_at",
        "Membuat penilaian langsung",
        lambda g: f"{g.title} ({place(g.teaching_assignment)})",
    )
    add(
        QuizSession.objects.filter(created_by=teacher, **in_school).select_related(*related),
        "finished_at",
        "Menyelesaikan Kuis QR",
        lambda q: f"{q.title} ({place(q.teaching_assignment)})",
    )
    # Menilai tugas & mengisi presensi: dikelompokkan per tugas/pertemuan agar tidak berulang per siswa.
    graded = (
        Submission.objects.filter(graded_by=teacher, task__teaching_assignment__classroom__school=school)
        .filter(**_date_range("graded_at", date_from, date_to))
        .values(
            "task__title",
            "task__teaching_assignment__subject__name",
            "task__teaching_assignment__classroom__name",
        )
        .annotate(n=Count("id"), last=Max("graded_at"))
        .order_by("-last")
    )
    for row in graded[:LIST_LIMIT]:
        events.append(
            _event(
                row["last"],
                "Menilai tugas",
                f"{row['task__title']} – {row['n']} pengumpulan ({row['task__teaching_assignment__subject__name']}"
                f" – {row['task__teaching_assignment__classroom__name']})",
            )
        )
    filled = (
        Attendance.objects.filter(recorded_by=teacher, session__teaching_assignment__classroom__school=school)
        .filter(**_date_range("updated_at", date_from, date_to))
        .values("session__title", "session__teaching_assignment__classroom__name")
        .annotate(n=Count("id"), last=Max("updated_at"))
        .order_by("-last")
    )
    for row in filled[:LIST_LIMIT]:
        events.append(
            _event(
                row["last"],
                "Mengisi presensi",
                f"{row['session__title']} – {row['session__teaching_assignment__classroom__name']} ({row['n']} siswa)",
            )
        )
    events.sort(key=lambda e: e["at"], reverse=True)
    return events[:LIST_LIMIT]


def teacher_detail(school, teacher, period):
    progress = teacher_progress(school, period, {"teacher": teacher.pk})
    row = next((r for r in progress["teachers"] if r["id"] == teacher.pk), None)
    assignments = scoped_assignments(school, {"teacher": teacher.pk})
    meetings = meeting_stats(school, assignments, period["date_from"], period["date_to"])
    breakdown = []
    for assignment in assignments:
        counts = content_counts(team_ids([assignment]), period["date_from"], period["date_to"])
        stats = meetings["by_assignment"][assignment.id]
        jp = teacher_jp(meetings, [assignment], weeks_in(period["date_from"], period["date_to"]))
        breakdown.append(
            {
                "id": assignment.id,
                "subject": assignment.subject.name,
                "classroom": assignment.classroom.name,
                "classroom_id": assignment.classroom_id,
                "meetings_scheduled": stats["scheduled"],
                "meetings_recorded": stats["recorded"],
                "jp": jp,
                "counts": {code: counts[code].get(teacher.pk, 0) for code in COUNTED},
            }
        )
    return {
        "period": period,
        "indicators": progress["indicators"],
        "bands": progress["bands"],
        "teacher": row
        or {"id": teacher.pk, "full_name": teacher.full_name, "nip": teacher.nip, "assignments": []},
        "assignments": breakdown,
        "history": teacher_history(school, teacher, period["date_from"], period["date_to"]),
    }


# --- Nilai siswa (untuk kelas & siswa) ---


def subject_scores(classroom, student_ids=None):
    """{(id siswa, id mapel): [nilai skala 100]} dari tugas dinilai, penilaian langsung, dan asesmen
    (pengerjaan dengan nilai tertinggi per asesmen)."""
    result = defaultdict(list)
    in_class = {"teaching_assignment__classroom": classroom}

    submissions = Submission.objects.filter(
        task__teaching_assignment__classroom=classroom, score__isnull=False
    )
    entries = GradeEntry.objects.filter(
        activity__teaching_assignment__classroom=classroom, status=EntryStatus.PRESENT, score__isnull=False
    )
    attempts = Attempt.objects.filter(
        assessment__teaching_assignment__classroom=classroom, submitted_at__isnull=False, score__isnull=False
    )
    if student_ids is not None:
        submissions = submissions.filter(student_id__in=student_ids)
        entries = entries.filter(student_id__in=student_ids)
        attempts = attempts.filter(student_id__in=student_ids)

    for student, subject, score, max_score in submissions.values_list(
        "student_id", "task__teaching_assignment__subject_id", "score", "task__max_score"
    ):
        result[(student, subject)].append(float(score) / max_score * 100)
    for student, subject, score in entries.values_list(
        "student_id", "activity__teaching_assignment__subject_id", "score"
    ):
        result[(student, subject)].append(float(score))

    max_scores = dict(
        Assessment.objects.filter(**in_class)
        .annotate(points=Sum("questions__points"))
        .values_list("id", "points")
        .order_by()
    )
    best = {}
    for student, assessment, subject, score in attempts.values_list(
        "student_id", "assessment_id", "assessment__teaching_assignment__subject_id", "score"
    ):
        value = percentage(score, max_scores.get(assessment))
        key = (student, assessment)
        if value is not None and (key not in best or value > best[key][1]):
            best[key] = (subject, value)
    for (student, _assessment), (subject, value) in best.items():
        result[(student, subject)].append(value)
    return result


def _average(values):
    return round(sum(values) / len(values), 1) if values else None


def _class_subjects(classroom):
    """Mapel di kelas ini (satu baris per mapel, guru tim digabung)."""
    subjects = {}
    rows = TeachingAssignment.objects.filter(classroom=classroom).select_related("subject", "teacher")
    for assignment in rows.order_by("subject__name", "teacher__full_name"):
        item = subjects.setdefault(
            assignment.subject_id,
            {"id": assignment.subject_id, "name": assignment.subject.name, "teachers": []},
        )
        item["teachers"].append(assignment.teacher.full_name)
    return list(subjects.values())


def last_grade_by_subject(classroom):
    """{id mapel: waktu nilai terakhir diinput} untuk kelas ini."""
    latest = {}
    sources = [
        (
            GradeActivity.objects.filter(teaching_assignment__classroom=classroom),
            "teaching_assignment__subject",
            "created_at",
        ),
        (
            Submission.objects.filter(task__teaching_assignment__classroom=classroom, score__isnull=False),
            "task__teaching_assignment__subject",
            "graded_at",
        ),
        (
            Attempt.objects.filter(assessment__teaching_assignment__classroom=classroom, score__isnull=False),
            "assessment__teaching_assignment__subject",
            "submitted_at",
        ),
    ]
    for queryset, subject_field, time_field in sources:
        rows = (
            queryset.filter(**{f"{time_field}__isnull": False})
            .values(subject_field)
            .annotate(last=Max(time_field))
            .order_by(subject_field)
        )
        for row in rows:
            subject, moment = row[subject_field], row["last"]
            if subject not in latest or moment > latest[subject]:
                latest[subject] = moment
    return latest


def classroom_students(classroom):
    return User.objects.filter(classroom=classroom, role=Role.STUDENT, is_active=True).order_by("full_name")


def classroom_report(school, classroom, period):
    reader = SettingReader(school)
    students = list(classroom_students(classroom))
    records = attendance_services.in_period(
        Attendance.objects.filter(session__teaching_assignment__classroom=classroom),
        period["date_from"],
        period["date_to"],
    )
    attendance = {row["student"]: row for row in attendance_services.summarize(students, records)}
    rates = [row["rate"] for row in attendance.values() if row["rate"] is not None]

    subjects = _class_subjects(classroom)
    latest = last_grade_by_subject(classroom)
    marks = subject_scores(classroom)
    student_rows = {s.pk: {"id": s.pk, "full_name": s.full_name, "nis": s.nis, "below": []} for s in students}
    for subject in subjects:
        kkm = reader.get("nilai.kkm", classroom=classroom, subject=subject["id"])
        last = latest.get(subject["id"])
        subject["kkm"] = kkm
        subject["last_grade_at"] = last
        subject["graded_in_period"] = bool(
            last and period["date_from"] <= _local_date(last) <= period["date_to"]
        )
        below = 0
        averages = []
        for student in students:
            average = _average(marks.get((student.pk, subject["id"]), []))
            if average is None:
                continue
            averages.append(average)
            if average < kkm:
                below += 1
                student_rows[student.pk]["below"].append(
                    {"subject": subject["name"], "average": average, "kkm": kkm}
                )
        subject["below_kkm"] = below
        subject["average"] = _average(averages)

    for student in students:
        student_rows[student.pk]["attendance_rate"] = attendance[student.pk]["rate"]
    return {
        "period": period,
        "classroom": {
            "id": classroom.pk,
            "name": classroom.name,
            "major": classroom.major,
            "academic_year": classroom.academic_year,
            "homeroom_teacher": getattr(classroom.homeroom_teacher, "full_name", None),
        },
        "student_count": len(students),
        "attendance_rate": _average(rates),
        "subjects": subjects,
        "subjects_graded": sum(1 for s in subjects if s["graded_in_period"]),
        "students_below_kkm": sum(1 for row in student_rows.values() if row["below"]),
        "students": list(student_rows.values()),
    }


def student_report(school, student, period):
    reader = SettingReader(school)
    classroom = student.classroom
    records = attendance_services.in_period(
        Attendance.objects.filter(student=student), period["date_from"], period["date_to"]
    )
    attendance = attendance_services.summarize([student], records)[0]
    subjects = []
    pending = []
    if classroom is not None and classroom.school_id == school.pk:
        marks = subject_scores(classroom, [student.pk])
        for subject in _class_subjects(classroom):
            average = _average(marks.get((student.pk, subject["id"]), []))
            kkm = reader.get("nilai.kkm", classroom=classroom, subject=subject["id"])
            subjects.append(
                {
                    **subject,
                    "average": average,
                    "kkm": kkm,
                    "below_kkm": average is not None and average < kkm,
                }
            )
        submitted = Submission.objects.filter(student=student, task=OuterRef("pk"))
        overdue = (
            Task.objects.filter(
                teaching_assignment__classroom=classroom, is_published=True, due_at__lt=timezone.now()
            )
            .exclude(Exists(submitted))
            .select_related("teaching_assignment__subject")
            .order_by("-due_at")
        )
        pending = [
            {"id": t.pk, "title": t.title, "subject": t.teaching_assignment.subject.name, "due_at": t.due_at}
            for t in overdue[:LIST_LIMIT]
        ]
    return {
        "period": period,
        "student": {
            "id": student.pk,
            "full_name": student.full_name,
            "nis": student.nis,
            "classroom": getattr(classroom, "name", None),
            "classroom_id": getattr(classroom, "pk", None),
        },
        "attendance": attendance,
        "subjects": subjects,
        "pending_tasks": pending,
        "last_activity": last_activity(school, [student.pk]).get(student.pk),
    }


# --- Peringatan ---


def alerts(school, period, filters):
    reader = SettingReader(school)
    idle_days = reader.get("monitoring.peringatan_hari")
    min_attendance = reader.get("monitoring.batas_kehadiran")
    min_jp = reader.get("monitoring.batas_jp")
    now = timezone.now()
    assignments = scoped_assignments(school, filters)
    by_id = {a.id: a for a in assignments}

    # Guru tanpa aktivitas N hari (hanya guru yang punya kelas di tahun ajaran aktif).
    teachers = sorted({a.teacher for a in assignments}, key=lambda t: (t.full_name, t.pk))
    latest = last_activity(school, [t.pk for t in teachers])
    idle = []
    for teacher in teachers:
        last = latest.get(teacher.pk)
        if last is None or last < now - timedelta(days=idle_days):
            idle.append({"id": teacher.pk, "full_name": teacher.full_name, "last_activity": last})

    meetings = meeting_stats(school, assignments, period["date_from"], period["date_to"])
    weeks = weeks_in(period["date_from"], period["date_to"])
    low_jp = []
    for teacher in teachers:
        own = [a for a in assignments if a.teacher_id == teacher.pk]
        jp = teacher_jp(meetings, own, weeks)
        if jp["rate"] is not None and jp["rate"] < min_jp:
            low_jp.append({"id": teacher.pk, "full_name": teacher.full_name, **jp})
    missing = []
    for assignment_id, day in sorted(meetings["missing"], key=lambda m: m[1], reverse=True)[:LIST_LIMIT]:
        assignment = by_id[assignment_id]
        missing.append(
            {
                "date": day,
                "teacher": assignment.teacher.full_name,
                "teacher_id": assignment.teacher_id,
                "subject": assignment.subject.name,
                "classroom": assignment.classroom.name,
            }
        )

    # Kelas tanpa nilai baru dalam sebulan.
    classroom_ids = {a.classroom_id for a in assignments}
    stale = []
    for classroom in Classroom.objects.filter(pk__in=classroom_ids).order_by("grade", "name"):
        latest_grade = max(last_grade_by_subject(classroom).values(), default=None)
        if latest_grade is None or latest_grade < now - timedelta(days=STALE_GRADE_DAYS):
            stale.append({"id": classroom.pk, "name": classroom.name, "last_grade_at": latest_grade})

    # Siswa dengan kehadiran di bawah batas (pertemuan yang sudah dicatat di periode).
    records = attendance_services.in_period(
        Attendance.objects.filter(session__teaching_assignment__classroom_id__in=classroom_ids),
        period["date_from"],
        period["date_to"],
    )
    low = []
    counts = attendance_services.counts_by_student(records)
    students = User.objects.filter(pk__in=counts.keys(), is_active=True).select_related("classroom")
    for student in students.order_by("classroom__name", "full_name"):
        value = attendance_services.rate(counts[student.pk])
        if value is not None and value < min_attendance:
            low.append(
                {
                    "id": student.pk,
                    "full_name": student.full_name,
                    "classroom": getattr(student.classroom, "name", None),
                    "attendance_rate": value,
                }
            )
    return {
        "period": period,
        "idle_days": idle_days,
        "min_attendance": min_attendance,
        "stale_grade_days": STALE_GRADE_DAYS,
        "idle_teachers": idle,
        "min_jp": min_jp,
        "low_jp": low_jp,
        "missing_attendance": missing,
        "missing_attendance_total": len(meetings["missing"]),
        "stale_classrooms": stale,
        "low_attendance": low[:LIST_LIMIT],
    }


# --- Pilihan penyaring ---


def filter_options(school):
    from apps.school_settings.models import SubjectCategory

    year = current_academic_year(school)
    classrooms = Classroom.objects.filter(school=school, academic_year=year).order_by("grade", "name")
    teacher_ids = TeachingAssignment.objects.filter(classroom__in=classrooms).values("teacher")
    return {
        "academic_year": year,
        "majors": sorted({c.major for c in classrooms}),
        "classrooms": [{"id": c.pk, "name": c.name, "major": c.major} for c in classrooms],
        "categories": [
            {"id": c.pk, "name": c.name}
            for c in SubjectCategory.objects.filter(school=school, is_active=True).order_by("order", "name")
        ],
        "teachers": [
            {"id": t.pk, "full_name": t.full_name}
            for t in User.objects.filter(pk__in=teacher_ids).order_by("full_name")
        ],
    }
