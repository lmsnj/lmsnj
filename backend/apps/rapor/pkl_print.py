"""Data cetak Rapor PKL (sheet "RAPOR PKL"): nama sekolah & tahun ajaran, identitas (Nama, NISN, Kelas, Program &
Konsentrasi Keahlian, Tempat PKL, Tanggal mulai-selesai, Instruktur, Pembimbing), tabel TP (No, Tujuan Pembelajaran,
Skor, Deskripsi), Catatan, Ketidakhadiran (kosong = 0 Hari), tanda tangan Guru Pembimbing & Kepala Sekolah yang
menjabat pada tanggal rapor. Teks tetap & kertas dari template cetak `rapor_pkl`."""

from . import conversion, grades, locks, pkl, printing, services
from .leger import long_date
from .models import ReportState, SchoolProfile
from .report_print import person


def official_cells(class_group, term, objectives, predicates, row, book):
    """Sel TP versi resmi (RPT-I02): nilai = aturan konversi (tidak disimpan), predikat dari nilai resmi; deskripsi
    tetap jika predikatnya sama, selain itu deskripsi otomatis TP untuk predikat resmi."""
    texts = book.setdefault("texts", pkl.description_lookup(objectives))
    cells = {}
    for objective in objectives:
        cell = row["cells"][str(objective.id)]
        official = conversion.official_for_pkl(class_group, term, cell["score"], book["rules"])
        predicate = services.predicate_for(predicates, official)
        if predicate is not None and predicate.name == cell["predicate"]:
            description = cell["description"]
        else:
            description = texts.get((objective.id, predicate.id), "") if predicate else ""
        cells[str(objective.id)] = {"score": official, "description": description}
    return cells


def build(class_group, term, student_ids=None, version="resmi"):
    """`version` = "resmi" (bawaan) atau "murni" (internal, RPT-I04)."""
    school = class_group.school
    template = printing.template_for(school, printing.RAPOR_PKL)
    options = template["options"]
    profile = SchoolProfile.objects.filter(school=school).first()
    objectives, predicates, rows = pkl.sheet(class_group, term)
    book = {"rules": conversion.RuleBook(school.id)}
    mentors = {}
    for placement in class_group.pkl_placements.filter(term=term).select_related("mentor"):
        if placement.mentor_id:
            mentors[placement.student_id] = person(
                placement.mentor.full_name, options["teacher_id_label"], placement.mentor.nip
            )
    report_date = services.report_date_of(class_group, term)
    headmaster = None
    found = services.signatory_on(school, options["headmaster_position"], report_date)
    if found:
        headmaster = person(found.name, found.id_label, found.id_number)
    wanted = {int(i) for i in student_ids} if student_ids else None
    students = []
    for row in rows:
        if wanted is not None and row["id"] not in wanted:
            continue
        cells, average = row["cells"], row["average"]
        if version == "resmi":
            cells = official_cells(class_group, term, objectives, predicates, row, book)
            average = grades.average([c["score"] for c in cells.values()])
        students.append(
            {
                "id": row["id"],
                "full_name": row["full_name"],
                "nisn": row["nisn"],
                "place": row["place"],
                "starts_on": long_date(row["starts_on"]),
                "ends_on": long_date(row["ends_on"]),
                "instructor": row["instructor"],
                "mentor": mentors.get(row["id"]) or person(row["mentor_name"], "", ""),
                "objectives": [
                    {"statement": o.statement, "score": cells[str(o.id)]["score"],
                     "description": cells[str(o.id)]["description"]}
                    for o in objectives
                ],  # fmt: skip
                "average": average,
                "note": row["note"],
                "sick": row["sick"] or 0,
                "permit": row["permit"] or 0,
                "absent": row["absent"] or 0,
            }
        )
    program = class_group.program
    return {
        "version": version,
        "template": template,
        "final": locks.state_of(class_group, term) == ReportState.FINAL,
        "school": {"name": profile.name if profile else school.name},
        "class_group": {"id": class_group.id, "name": class_group.name},
        "program": {"name": program.program_name, "concentration": program.concentration},
        "term": {"id": term.id, "academic_year": term.academic_year, "semester": term.semester},
        "place_date": ", ".join(
            p for p in (profile.signing_city if profile else "", long_date(report_date)) if p
        ),
        "headmaster": headmaster,
        "students": students,
    }
