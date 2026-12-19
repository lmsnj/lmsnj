"""Rekap nilai asesmen untuk admin & wali kelas (baca saja).

- `classroom_recap`: satu kelas, baris = siswa, kolom = setiap asesmen terbit (dikelompokkan per mapel),
  plus rata-rata per mapel. Nilai sel = nilai akhir `results.final_result` (sama dengan layar guru).
- `assessment_groups` / `group_recap`: satu asesmen yang dipakai banyak kelas (mis. hasil "Salin ke
  Kelas Lain"). Asesmen dianggap sama jika mapel, judul (tanpa beda huruf besar/spasi), dan tahun
  ajarannya sama.

Rata-rata hanya dari nilai akhir yang sudah ada (belum mengerjakan / esai belum dinilai tidak dihitung).
"""

import io

from django.db.models import IntegerField, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce
from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from .export import HEADER_FILL, HEADER_FONT, STATUS_FILLS, status_label
from .models import Assessment, Attempt, Question
from .results import FAILED, NONE, PASSED, PENDING, REMEDIAL, final_result, percentage


def _mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 2) if values else None


def _with_max_score(queryset):
    points = (
        Question.objects.filter(assessment=OuterRef("pk"))
        .order_by()
        .values("assessment")
        .annotate(total=Sum("points"))
        .values("total")[:1]
    )
    return queryset.annotate(max_score=Coalesce(Subquery(points, output_field=IntegerField()), 0))


def _attempts_by_key(assessments):
    """{(id asesmen, id siswa): [pengerjaan]} + daftar semua pengerjaan (untuk siswa pindahan)."""
    attempts = list(
        Attempt.objects.filter(assessment__in=assessments).select_related("student").order_by("number")
    )
    by_key = {}
    for attempt in attempts:
        by_key.setdefault((attempt.assessment_id, attempt.student_id), []).append(attempt)
    return by_key, attempts


def _roster(classroom, attempts):
    """Siswa kelas saat ini + siswa yang sudah pindah tetapi pernah mengerjakan."""
    students = list(classroom.students.order_by("full_name"))
    current = {s.id for s in students}
    moved = {a.student_id: a.student for a in attempts if a.student_id not in current}
    return students + sorted(moved.values(), key=lambda s: s.full_name)


def _remedial_score(attempts, max_score):
    """Nilai ASLI remedial terakhir yang dikumpulkan (skala 100), mis. 80 walau nilai akhir dicatat = KKM."""
    remedials = [a for a in attempts if a.number > 1 and a.submitted_at and a.score is not None]
    if not remedials:
        return None
    return percentage(max(remedials, key=lambda a: a.number).score, max_score)


def remedial_text(cell):
    """Teks sel rekap: "35 (R: 80)" jika ada remedial, selain itu nilai akhir saja (untuk Excel)."""
    score = cell["score"]
    if score is None or cell.get("remedial_score") is None:
        return score
    return f"{_number_text(score)} (R: {_number_text(cell['remedial_score'])})"


def _number_text(value):
    return f"{value:g}".replace(".", ",")


def _cell(result, attempts, max_score):
    return {
        "status": result["status"],
        "score": result["final_score"],
        "first_score": result["first_score"],
        "remedial_score": _remedial_score(attempts, max_score),
        "passed_by_remedial": result["passed_by_remedial"],
        "label": status_label(result, attempts[-1] if attempts else None),
    }


def _student(student):
    return {"id": student.id, "full_name": student.full_name, "nis": student.nis}


def _counts(cells):
    """Ringkasan satu asesmen dari sel-sel siswanya."""
    statuses = [c["status"] for c in cells]
    return {
        "students": len(cells),
        "submitted": sum(1 for s in statuses if s != NONE),
        "not_submitted": statuses.count(NONE),
        "pending": statuses.count(PENDING),
        "passed": statuses.count(PASSED),
        "remedial": statuses.count(REMEDIAL),
        "failed": statuses.count(FAILED),
        "average": _mean(c["score"] for c in cells),
    }


def classroom_recap(classroom):
    assessments = list(
        _with_max_score(
            Assessment.objects.filter(teaching_assignment__classroom=classroom, is_published=True)
        )
        .select_related("teaching_assignment__subject")
        .order_by("teaching_assignment__subject__name", "due_at", "id")
    )
    by_key, attempts = _attempts_by_key(assessments)
    students = _roster(classroom, attempts)

    subjects = {}
    for a in assessments:
        subject = a.teaching_assignment.subject
        entry = subjects.setdefault(
            subject.id, {"id": subject.id, "code": subject.code, "name": subject.name, "assessments": []}
        )
        entry["assessments"].append(
            {
                "id": a.id,
                "title": a.title,
                "due_at": a.due_at,
                "passing_score": a.passing_score,
                "is_past_due": a.is_past_due,
            }
        )

    rows = []
    cells_per_assessment = {a.id: [] for a in assessments}
    for student in students:
        results = {}
        for a in assessments:
            mine = by_key.get((a.id, student.id), [])
            cell = _cell(final_result(a, mine, a.max_score), mine, a.max_score)
            results[a.id] = cell
            cells_per_assessment[a.id].append(cell)
        averages = {
            sid: _mean(results[item["id"]]["score"] for item in entry["assessments"])
            for sid, entry in subjects.items()
        }
        rows.append(
            {
                "student": _student(student),
                "results": results,
                "averages": averages,
                "overall": _mean(averages.values()),
            }
        )
    return {
        "classroom": {
            "id": classroom.id,
            "name": classroom.name,
            "academic_year": classroom.academic_year,
            "homeroom_teacher_name": getattr(classroom.homeroom_teacher, "full_name", None),
        },
        "subjects": list(subjects.values()),
        "rows": rows,
        "summary": {aid: _counts(cells) for aid, cells in cells_per_assessment.items()},
        "class_average": _mean(row["overall"] for row in rows),
    }


def _group_key(assessment):
    return (
        assessment.teaching_assignment.subject_id,
        " ".join(assessment.title.lower().split()),
        assessment.teaching_assignment.classroom.academic_year,
    )


def _school_assessments(school):
    return (
        Assessment.objects.filter(teaching_assignment__classroom__school=school, is_published=True)
        .select_related("teaching_assignment__subject", "teaching_assignment__classroom")
        .order_by("-due_at", "id")
    )


def assessment_groups(school):
    """Daftar asesmen terbit sekolah ini, digabung per (mapel, judul, tahun ajaran); terbaru dulu."""
    groups = {}
    for a in _school_assessments(school):
        key = _group_key(a)
        if key not in groups:
            groups[key] = {
                "assessment": a.id,  # wakil grup, dipakai untuk membuka rinciannya
                "title": a.title,
                "subject_name": a.teaching_assignment.subject.name,
                "academic_year": key[2],
                "due_at": a.due_at,
                "classrooms": [],
            }
        groups[key]["classrooms"].append(a.teaching_assignment.classroom.name)
    for group in groups.values():
        group["classrooms"] = sorted(set(group["classrooms"]))
    return list(groups.values())


def group_recap(assessment):
    """Rekap asesmen `assessment` + semua asesmen kembarnya di kelas lain (mapel, judul, tahun sama)."""
    key = _group_key(assessment)
    school = assessment.teaching_assignment.classroom.school
    members = [
        a
        for a in _with_max_score(_school_assessments(school)).filter(
            teaching_assignment__subject_id=key[0], teaching_assignment__classroom__academic_year=key[2]
        )
        if _group_key(a) == key
    ]
    members.sort(key=lambda a: a.teaching_assignment.classroom.name)
    by_key, attempts = _attempts_by_key(members)
    classrooms = []
    all_cells = []
    for a in members:
        classroom = a.teaching_assignment.classroom
        students = []
        for student in _roster(classroom, [x for x in attempts if x.assessment_id == a.id]):
            mine = by_key.get((a.id, student.id), [])
            students.append(
                {"student": _student(student), **_cell(final_result(a, mine, a.max_score), mine, a.max_score)}
            )
        all_cells.extend(students)
        classrooms.append(
            {
                "assessment": a.id,
                "classroom": {"id": classroom.id, "name": classroom.name},
                "passing_score": a.passing_score,
                "due_at": a.due_at,
                "summary": _counts(students),
                "students": students,
            }
        )
    return {
        "title": assessment.title,
        "subject_name": assessment.teaching_assignment.subject.name,
        "academic_year": key[2],
        "classrooms": classrooms,
        "summary": _counts(all_cells),
    }


# --- Excel ----------------------------------------------------------------------------------------------


def _sheet(sheet, headers, rows, widths):
    """Isi satu lembar: judul kolom hijau + baris; `rows` = [(sel, status untuk warna atau None)]."""
    sheet.append(headers)
    for cell in sheet[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    for values, statuses in rows:
        sheet.append(values)
        for column, status in statuses.items():
            fill = STATUS_FILLS.get(status)
            if fill:
                sheet.cell(row=sheet.max_row, column=column).fill = fill
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "D2"


def _save(workbook):
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def classroom_recap_xlsx(recap):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Rekap Asesmen"
    columns = [(s, a) for s in recap["subjects"] for a in s["assessments"]]
    headers = ["No", "NIS", "Nama"]
    headers += [f"{s['code']} - {a['title']}" for s, a in columns]
    headers += [f"Rata-rata {s['code']}" for s in recap["subjects"]] + ["Rata-rata"]
    rows = []
    for number, row in enumerate(recap["rows"], start=1):
        values = [number, row["student"]["nis"] or "", row["student"]["full_name"]]
        statuses = {}
        for index, (_, a) in enumerate(columns):
            cell = row["results"][a["id"]]
            values.append(
                remedial_text(cell)
                if cell["score"] is not None
                else cell["label"] if cell["status"] == PENDING else None
            )
            statuses[4 + index] = cell["status"]
        values += [row["averages"][s["id"]] for s in recap["subjects"]] + [row["overall"]]
        rows.append((values, statuses))
    _sheet(sheet, headers, rows, [5, 14, 30] + [16] * (len(headers) - 3))
    return _save(workbook)


def group_recap_xlsx(recap):
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Ringkasan"
    _sheet(
        summary,
        ["No", "Kelas", "KKM", "Siswa", "Mengumpulkan", "Belum", "Tuntas", "Remedial", "Belum Tuntas",
         "Menunggu Nilai Esai", "Rata-rata"],
        [
            (
                [n, c["classroom"]["name"], c["passing_score"], s["students"], s["submitted"], s["not_submitted"],
                 s["passed"], s["remedial"], s["failed"], s["pending"], s["average"]],
                {},
            )
            for n, c in enumerate(recap["classrooms"], start=1)
            for s in [c["summary"]]
        ],
        [5, 16, 8, 8, 14, 8, 8, 10, 13, 18, 10],
    )  # fmt: skip
    detail = workbook.create_sheet("Nilai Siswa")
    rows = []
    number = 0
    for c in recap["classrooms"]:
        for s in c["students"]:
            number += 1
            rows.append(
                (
                    [number, c["classroom"]["name"], s["student"]["nis"] or "", s["student"]["full_name"],
                     s["label"], s["first_score"], s["remedial_score"], s["score"]],
                    {5: s["status"]},
                )
            )  # fmt: skip
    _sheet(
        detail,
        ["No", "Kelas", "NIS", "Nama", "Status", "Nilai Pengerjaan Utama", "Nilai Remedial", "Nilai Akhir"],
        rows,
        [5, 16, 14, 30, 22, 20, 14, 12],
    )
    return _save(workbook)
