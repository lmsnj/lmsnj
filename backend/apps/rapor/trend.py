"""Grafik perkembangan nilai siswa lintas semester (RPT-L01..L03).

Dibaca dari nilai rapor yang sudah ada (`rpt_grade`, termasuk hasil Impor Rapor Lama), satu titik per semester
(rombel + semester) per mapel. Mapel yang sama di semester berbeda dicocokkan lewat mapel LMS (`curriculum.subject`).
Rata-rata semester = rata-rata nilai mapel yang ada (sama dengan kolom Rata-rata leger, dibulatkan 2 desimal);
peringkat = urutan rata-rata di rombelnya pada semester itu (nilai sama = peringkat sama).

`version` = "resmi" (bawaan; satu-satunya untuk siswa) atau "murni" (staf, RPT-I05).
`allowed` = daftar (rombel, semester) yang boleh ditampilkan (siswa: hanya rapor yang sudah dirilis); None = semua.
"""

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from . import conversion, grades, services
from .models import ReportGrade


def _avg(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return float((Decimal(sum(values)) / len(values)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _ranks(averages):
    """{siswa: rata-rata} -> {siswa: peringkat} (nilai sama = peringkat sama, gaya 1,2,2,4)."""
    ordered = sorted((v for v in averages.values() if v is not None), reverse=True)
    return {sid: (ordered.index(v) + 1 if v is not None else None) for sid, v in averages.items()}


def build(student, version=conversion.VERSION_OFFICIAL, allowed=None):
    field = "official_score" if version == conversion.VERSION_OFFICIAL else "score"
    rows = (
        ReportGrade.objects.followed()
        .filter(student=student)
        .exclude(**{f"{field}__isnull": True})
        .select_related("class_group__program", "term", "curriculum__subject", "curriculum__subject_group")
        .order_by(
            "term__academic_year", "term__semester", "curriculum__subject_group__order", "curriculum__order"
        )
    )
    semesters, by_subject, subject_names, subject_order = {}, defaultdict(dict), {}, []
    for grade in rows:
        key = (grade.class_group_id, grade.term_id)
        if allowed is not None and key not in allowed:
            continue
        if key not in semesters:
            if not grades.present_in(student, grade.term):
                continue
            semesters[key] = {"class_group": grade.class_group, "term": grade.term, "scores": []}
        score = getattr(grade, field)
        semesters[key]["scores"].append(score)
        subject = grade.curriculum.subject
        if subject.id not in subject_names:
            subject_names[subject.id] = subject.name
            subject_order.append(subject.id)
        by_subject[subject.id][key] = score

    keys = sorted(
        semesters, key=lambda k: (semesters[k]["term"].academic_year, semesters[k]["term"].semester)
    )
    result_semesters = []
    for key in keys:
        info = semesters[key]
        group, term = info["class_group"], info["term"]
        classmates = defaultdict(list)
        for sid, value in (
            ReportGrade.objects.followed()
            .filter(class_group=group, term=term)
            .exclude(**{f"{field}__isnull": True})
            .values_list("student_id", field)
        ):
            classmates[sid].append(value)
        ranks = _ranks({sid: _avg(values) for sid, values in classmates.items()})
        result_semesters.append(
            {"key": f"{group.id}-{term.id}", "class_group": group.id, "class_group_name": group.name,
             "term": term.id, "academic_year": term.academic_year, "semester": term.semester,
             "semester_number": services.semester_number(group, term), "average": _avg(info["scores"]),
             "subjects": len(info["scores"]), "rank": ranks.get(student.id), "class_size": len(classmates)}
        )  # fmt: skip

    subjects = []
    for subject_id in subject_order:
        points = [by_subject[subject_id].get(key) for key in keys]
        present = [p for p in points if p is not None]
        change = present[-1] - present[-2] if len(present) >= 2 else None
        subjects.append(
            {"id": subject_id, "name": subject_names[subject_id], "scores": points, "latest": present[-1],
             "change": change, "average": _avg(present)}
        )  # fmt: skip
    averages = [s["average"] for s in result_semesters]
    present = [a for a in averages if a is not None]
    return {
        "student": {
            "id": student.id,
            "full_name": student.full_name,
            "nis": student.nis,
            "nisn": student.nisn,
        },
        "version": version,
        "semesters": result_semesters,
        "subjects": subjects,
        "summary": {
            "overall_average": _avg(present),
            "change": round(present[-1] - present[-2], 2) if len(present) >= 2 else None,
            "best": max(subjects, key=lambda s: s["average"])["name"] if subjects else None,
            "improved": sorted([s["name"] for s in subjects if (s["change"] or 0) > 0]),
            "declined": sorted([s["name"] for s in subjects if (s["change"] or 0) < 0]),
        },
    }
