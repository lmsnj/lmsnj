"""Pengumpulan Nilai (RPT-J05): guru mana yang sudah / belum mengumpulkan nilai rapor semester ini. Baca saja.

Beda dengan Dasbor Progres: di sana nilai SAS hasil tarik LMS sudah dihitung "terisi"; di sini yang dihitung hanya nilai
yang benar-benar dikumpulkan guru:
- Form Nilai Guru yang diunggah guru itu sendiri (`TeacherScore`), atau
- nilai akhir yang diisi langsung (diketik di tabel, impor Excel, form diunggah admin, PKL) = berlaku untuk semua
  gurunya, karena nilai itu tidak lagi menunggu siapa pun.
Yang wajib mengumpulkan = yang boleh mengisi nilainya (`access.owners_of`).
"""

from collections import Counter, defaultdict

from . import access, grades, services
from .models import ClassGroup, GradeSource, ReportGrade, TeacherScore

DEFAULT_MESSAGE = (
    "Assalamu'alaikum {nama}, mohon bantuannya mengumpulkan nilai rapor semester ini:\n{rincian}\n"
    "Caranya: menu Rapor > Nilai > Form Nilai Guru, unduh Excel, isi, lalu unggah lagi. Terima kasih."
)


def build(school, term):
    groups = list(ClassGroup.objects.filter(school=school, academic_year=term.academic_year).order_by("name"))
    teachers_of = access.class_teachers([g.classroom_id for g in groups])
    own, last_upload, with_parts = defaultdict(set), {}, set()
    for score in TeacherScore.objects.filter(
        grade__term=term, grade__class_group__in=groups, grade__source=GradeSource.FORM
    ).select_related("grade", "teacher"):
        grade = score.grade
        own[(score.teacher, grade.class_group_id, grade.curriculum_id)].add(grade.student_id)
        with_parts.add(grade.id)
        last = last_upload.get(score.teacher_id)
        last_upload[score.teacher_id] = max(last, score.updated_at) if last else score.updated_at
    direct = defaultdict(set)
    for pk, group_id, curriculum_id, student_id in (
        ReportGrade.objects.filter(term=term, class_group__in=groups, score__isnull=False)
        .exclude(source=GradeSource.LMS)
        .values_list("id", "class_group_id", "curriculum_id", "student_id")
    ):
        if pk not in with_parts:
            direct[(group_id, curriculum_id)].add(student_id)

    rows, expected_keys, subject_names = {}, set(), {}
    for group in groups:
        members = {m.student_id: m.student.full_name for m in grades.members_of(group, term)}
        if not members:
            continue
        for curriculum in grades.curricula_for(group, term):
            subject_names[(group.id, curriculum.id)] = (curriculum.subject.name, group.name)
            for owner in access.owners_of(group, curriculum, teachers_of) or [None]:
                key = (owner, group.id, curriculum.id)
                expected_keys.add(key)
                done = own.get(key, set()) | direct[(group.id, curriculum.id)]
                missing = [name for pk, name in members.items() if pk not in done]
                row = rows.setdefault(
                    owner.id if owner else None,
                    {"id": owner.id if owner else None, "name": owner.full_name if owner else "Belum ada guru",
                     "last_upload": last_upload.get(owner.id) if owner else None, "items": []},
                )  # fmt: skip
                row["items"].append(
                    {"class_group": group.id, "class_group_name": group.name, "grade": group.grade,
                     "curriculum": curriculum.id, "subject": curriculum.subject.name,
                     "collected": len(members) - len(missing), "expected": len(members), "missing": missing}
                )  # fmt: skip
    # Unggahan guru yang bukan pengampu kelas itu tetap ikut dirata-rata, jadi perlu terlihat.
    outside = [
        {"teacher": key[0].full_name, "subject": subject_names[key[1:]][0],
         "class_group_name": subject_names[key[1:]][1], "count": len(students)}
        for key, students in own.items()
        if key not in expected_keys and key[1:] in subject_names
    ]  # fmt: skip
    return {
        "term": {"id": term.id, "academic_year": term.academic_year, "semester": term.semester},
        "report_date": services.term_report_date(term),
        "grades": sorted({g.grade for g in groups}, key=lambda grade: (len(grade), grade)),
        # tingkat yang belum punya nilai apa pun (mis. XII yang masih PKL) tidak dicentang saat dibuka
        "graded": sorted(graded_levels(groups, term)),
        "teachers": sorted(rows.values(), key=lambda r: (r["id"] is not None, r["name"])),
        "outside": sorted(outside, key=lambda r: (r["teacher"], r["class_group_name"], r["subject"])),
        "default_message": DEFAULT_MESSAGE,
    }


def graded_levels(groups, term):
    """Tingkat yang sudah punya nilai apa pun semester ini."""
    counts = Counter(
        ReportGrade.objects.filter(term=term, class_group__in=groups, score__isnull=False).values_list(
            "class_group__grade", flat=True
        )
    )
    return set(counts)


def details_for(data, user_id, grade_names=None):
    """Baris rincian pengingat: mapel-kelas guru ini yang belum lengkap (hanya tingkat `grade_names` bila diisi)."""
    return [
        f"- {item['subject']} {item['class_group_name']}: "
        + ("belum dikumpulkan" if not item["collected"] else f"kurang {len(item['missing'])} siswa")
        for row in data["teachers"]
        if row["id"] == user_id
        for item in row["items"]
        if item["missing"] and (not grade_names or item["grade"] in grade_names)
    ]
