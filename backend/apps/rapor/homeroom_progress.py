"""Progres Wali Kelas (RPT-J06): isian wajib wali kelas per rombel yang sudah / belum lengkap. Baca saja.

- Wajib = yang hanya bisa diisi wali kelas: ketidakhadiran dan catatan wali kelas (sama dengan "Belum: ..." di layar
  Wali Kelas). Ekskul ditampilkan tetapi boleh kosong.
- Menunggu pihak lain = tidak ditagihkan ke wali kelas: nilai (guru mapel), kokurikuler (otomatis dari nilai), dan
  NISN / nomor induk (admin).
- Rapor yang sudah diajukan / final terkunci, jadi tidak ditagih lagi.
"""

from . import collection, grades, homeroom, locks, services
from .models import ClassGroup, ReportGrade, ReportState, SemesterRecord

DAY_FIELDS = ("sick", "permit", "absent")
DEFAULT_MESSAGE = (
    "Assalamu'alaikum {nama}, mohon bantuannya melengkapi data wali kelas untuk rapor semester ini:\n{rincian}\n"
    "Caranya: menu Rapor > Wali Kelas, isi langsung di daftar siswa. Terima kasih."
)
LABELS = {"attendance": "ketidakhadiran", "note": "catatan wali kelas"}


def _names(rows, is_missing):
    return [r["full_name"] for r in rows if is_missing(r)]


def build(school, term, teacher=None):
    """`teacher` diisi = hanya rombel yang ia walikan."""
    groups = ClassGroup.objects.filter(school=school, academic_year=term.academic_year)
    if teacher is not None:
        groups = groups.filter(homeroom_teacher=teacher)
    groups = list(groups.select_related("homeroom_teacher", "program", "school").order_by("grade", "name"))
    states = locks.state_map(term=term, class_group__in=groups)
    last_update = {}
    for group_id, updated in SemesterRecord.objects.filter(term=term, class_group__in=groups).values_list(
        "class_group_id", "updated_at"
    ):
        last_update[group_id] = max(updated, last_update.get(group_id, updated))
    filled_cells = set(
        ReportGrade.objects.filter(term=term, class_group__in=groups, score__isnull=False).values_list(
            "class_group_id", "curriculum_id", "student_id"
        )
    )

    rows = []
    for group in groups:
        members = grades.members_of(group, term)
        if not members:
            continue
        sheet = homeroom.sheet(group, term)
        curricula = grades.curricula_for(group, term)
        teacher_of = group.homeroom_teacher
        rows.append(
            {
                "id": group.id,
                "name": group.name,
                "grade": group.grade,
                "homeroom_teacher": (
                    {"id": teacher_of.id, "name": teacher_of.full_name} if teacher_of else None
                ),
                "state": states.get((group.id, term.id), ReportState.DRAFT),
                "members": len(members),
                "last_update": last_update.get(group.id),
                "missing": {
                    "attendance": _names(sheet, lambda r: all(r[f] is None for f in DAY_FIELDS)),
                    "note": _names(sheet, lambda r: not r["homeroom_note"]),
                },
                "without_extras": _names(sheet, lambda r: not r["extras"]),
                "waiting": {
                    "grades": sum(
                        (group.id, c.id, m.student_id) not in filled_cells for c in curricula for m in members
                    ),
                    "co_curricular": len(_names(sheet, lambda r: not r["co_curricular"])),
                    "identity": [
                        m.student.full_name for m in members if not m.student.nisn or not m.student.nis
                    ],
                },
            }
        )
    return {
        "term": {"id": term.id, "academic_year": term.academic_year, "semester": term.semester},
        "report_date": services.term_report_date(term),
        "own": teacher is not None,
        "grades": sorted({g.grade for g in groups}, key=lambda grade: (len(grade), grade)),
        "graded": sorted(collection.graded_levels(groups, term)),
        "class_groups": rows,
        "default_message": DEFAULT_MESSAGE,
    }


def details_for(data, user_id, grade_names=None):
    """Baris rincian pengingat untuk satu wali kelas (hanya tingkat `grade_names` bila diisi)."""
    lines = []
    for row in data["class_groups"]:
        teacher = row["homeroom_teacher"]
        if not teacher or teacher["id"] != user_id or row["state"] != ReportState.DRAFT:
            continue
        if grade_names and row["grade"] not in grade_names:
            continue
        parts = [f"{LABELS[key]} {len(names)} siswa" for key, names in row["missing"].items() if names]
        if parts:
            lines.append(f"- {row['name']}: {', '.join(parts)} belum diisi")
        elif not any(row["waiting"].values()):
            lines.append(f"- {row['name']}: isian lengkap, tinggal klik Ajukan di Rapor > Status & Validasi")
    return lines
