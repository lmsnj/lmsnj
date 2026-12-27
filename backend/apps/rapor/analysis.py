"""Analisis nilai & daftar remedial per rombel-semester (RPT-H04, H05). Baca saja.

- Analisis (H04): per mapel rata-rata kelas, tertinggi, terendah, sebaran predikat; peringkat siswa dari rata-rata
  yang SAMA dengan leger (`grades.sheet`), jadi angkanya pasti cocok. Bisa diunduh .xlsx.
- Remedial (H05): siswa yang nilainya masuk predikat terendah (mis. Perlu Bimbingan) per mapel, plus status
  remedial di asesmen LMS. Asesmen remedial diatur guru di LMS (KKM & jumlah remedial pada asesmen); modul rapor
  hanya MEMBACA hasilnya. Nilai remedial masuk rapor lewat "Tarik nilai dari LMS" (`grades.pull_lms`, H06).
"""

import io
from collections import Counter

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from apps.common.excel import HEADER_FILL

from . import grades, services
from .models import GradeHistory


def lowest_predicate(predicates):
    return min(predicates, key=lambda p: p.min_score) if predicates else None


def rank(values):
    """[(kunci, nilai)] urut nilai turun -> {kunci: peringkat}; nilai sama = peringkat sama (1, 2, 2, 4)."""
    ordered = sorted(values, key=lambda item: -item[1])
    ranks, previous, position = {}, None, 0
    for index, (key, value) in enumerate(ordered, start=1):
        if value != previous:
            position, previous = index, value
        ranks[key] = position
    return ranks


def build(class_group, term, curricula):
    students, predicates = grades.sheet(class_group, term, curricula)
    names = [p.name for p in predicates]
    subjects = []
    for curriculum in curricula:
        cells = [(s, s["cells"][str(curriculum.id)]) for s in students]
        scored = [(s, c["score"]) for s, c in cells if c["score"] is not None]
        values = [score for _, score in scored]
        highest = max(values) if values else None
        counts = Counter(c["predicate"] for _, c in cells if c["score"] is not None)
        subjects.append(
            {
                "id": curriculum.id,
                "code": curriculum.leger_code or curriculum.subject.code,
                "subject_name": curriculum.subject.name,
                "subject_group": curriculum.subject_group.name,
                "count": len(values),
                "missing": len(students) - len(values),
                "average": grades.average(values),
                "highest": highest,
                "lowest": min(values) if values else None,
                "top_students": [s["full_name"] for s, score in scored if score == highest],
                "predicates": {name: counts.get(name, 0) for name in names},
            }
        )
    exact = [(s["id"], grades.exact_average([c["score"] for c in s["cells"].values()])) for s in students]
    ranks = rank([(key, value) for key, value in exact if value is not None])
    exact = dict(exact)
    by_predicate = Counter(
        p.name
        for p in (grades.predicate_for_average(predicates, v) for v in exact.values() if v is not None)
        if p
    )
    ranking = sorted(
        (
            {"id": s["id"], "number": s["number"], "full_name": s["full_name"], "average": s["average"],
             "rank": ranks.get(s["id"])}
            for s in students
        ),  # fmt: skip
        key=lambda r: (r["rank"] is None, r["rank"] or 0, r["full_name"]),
    )
    return {
        "class_group": {"id": class_group.id, "name": class_group.name},
        "term": {"id": term.id, "academic_year": term.academic_year, "semester": term.semester,
                 "semester_label": term.get_semester_display()},  # fmt: skip
        "semester_number": services.semester_number(class_group, term),
        "predicates": names,
        "subjects": subjects,
        "ranking": ranking,
        "class_average": grades.average([s["average"] for s in students if s["average"] is not None]),
        "average_predicates": {name: by_predicate.get(name, 0) for name in names},
        "student_count": len(students),
    }


def export(data):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Analisis Mapel"
    title = f"ANALISIS NILAI {data['class_group']['name']} - Semester {data['semester_number']} " \
            f"({data['term']['academic_year']} {data['term']['semester_label']})"  # fmt: skip
    sheet.append([title])
    sheet["A1"].font = Font(bold=True)
    headers = ["No", "Singkatan", "Mata Pelajaran", "Jumlah Nilai", "Rata-rata", "Tertinggi", "Terendah",
               *data["predicates"], "Nilai Tertinggi Diraih"]  # fmt: skip
    sheet.append(headers)
    for number, item in enumerate(data["subjects"], start=1):
        sheet.append(
            [number, item["code"], item["subject_name"], item["count"], item["average"], item["highest"],
             item["lowest"], *[item["predicates"][name] for name in data["predicates"]],
             ", ".join(item["top_students"])]
        )  # fmt: skip
    _style(sheet, len(headers), [6, 12, 40, 12, 11, 11, 11, *[16] * len(data["predicates"]), 40])
    ranking = workbook.create_sheet("Peringkat")
    ranking.append([f"PERINGKAT RATA-RATA {data['class_group']['name']}"])
    ranking["A1"].font = Font(bold=True)
    ranking.append(["Peringkat", "No Absen", "Nama", "Rata-rata"])
    for row in data["ranking"]:
        ranking.append([row["rank"], row["number"], row["full_name"], row["average"]])
    _style(ranking, 4, [11, 10, 40, 11])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _style(sheet, width, widths):
    for cell in sheet[2][:width]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEADER_FILL
    for index, size in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = size


def remedial_list(class_group, term, curricula):
    """Per mapel: siswa berpredikat terendah + siswa yang nilainya sudah diganti remedial, dengan status
    remedial di asesmen LMS (asesmen yang dihitung rumus bobot mapel itu)."""
    students, predicates = grades.sheet(class_group, term, curricula)
    low = lowest_predicate(predicates)
    by_id = {s["id"]: s for s in students}
    histories = {}
    for item in GradeHistory.objects.filter(
        grade__term=term, grade__curriculum__in=curricula, grade__student_id__in=by_id, reason="remedial"
    ).select_related("grade"):
        histories.setdefault((item.grade.student_id, item.grade.curriculum_id), []).append(
            {"old_score": item.old_score, "new_score": item.new_score, "note": item.note,
             "changed_at": item.changed_at}
        )  # fmt: skip
    accounts = {m.student_id: m.student.user_id for m in grades.members_of(class_group, term)}
    result = []
    for curriculum in curricula:
        rows = []
        details = None
        for student in students:
            cell = student["cells"][str(curriculum.id)]
            history = histories.get((student["id"], curriculum.id), [])
            needs = low is not None and cell["score"] is not None and cell["score"] <= low.max_score
            if not needs and not history:
                continue
            if details is None:
                details = (
                    grades.lms_details(class_group, term, curriculum)
                    if curriculum.weights and class_group.classroom_id
                    else {}
                )
            detail = details.get(accounts.get(student["id"])) or {}
            rows.append(
                {"id": student["id"], "full_name": student["full_name"], "score": cell["score"],
                 "predicate": cell["predicate"], "is_overridden": cell["is_overridden"], "needs_remedial": needs,
                 "lms_first": detail.get("first"), "lms_final": detail.get("final"),
                 "assessments": detail.get("items", []), "history": history}
            )  # fmt: skip
        result.append(
            {"id": curriculum.id, "code": curriculum.leger_code or curriculum.subject.code,
             "subject_name": curriculum.subject.name, "has_weights": bool(curriculum.weights), "students": rows}
        )  # fmt: skip
    return {
        "lowest_predicate": (
            {"name": low.name, "min_score": low.min_score, "max_score": low.max_score} if low else None
        ),
        "remedial_cap": grades.remedial_cap(class_group.school),
        "has_classroom": class_group.classroom_id is not None,
        "subjects": result,
    }
