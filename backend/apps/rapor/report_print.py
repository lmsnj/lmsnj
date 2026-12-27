"""Data cetak Rapor Semester (RPT-G02/G03), mengikuti sheet "RAPOR SMT n": identitas, Laporan Hasil Belajar per
kelompok mapel (nomor ulang per kelompok), kokurikuler, ekstrakurikuler, ketidakhadiran (kosong = 0 Hari), catatan wali
kelas, kotak tanggapan orang tua, dan tanda tangan orang tua / wali kelas / Kepala Sekolah yang menjabat pada tanggal
rapor. Semua teks tetap & ukuran kertas dari template cetak (`printing.py`)."""

from . import grades, homeroom, locks, printing, services
from .leger import long_date
from .models import ReportState, SchoolProfile


def school_address(profile):
    """Alamat di identitas rapor: jalan, desa, kecamatan, kab/kota (bagian yang kosong atau sudah tertulis di isian
    jalan dilewati)."""
    if profile is None:
        return ""
    street = profile.address.strip()
    parts = [profile.village, profile.district, profile.regency]
    return " ".join(p for p in [street, *(p for p in parts if p.casefold() not in street.casefold())] if p)


def person(name, label, number):
    return {"name": name, "id_text": f"{label}. {number}" if label and number else ""}


def build(class_group, term, student_ids=None, version="resmi"):
    """`version` = "resmi" (bawaan, rapor untuk dinas & siswa) atau "murni" (internal, RPT-I04)."""
    school = class_group.school
    template = printing.template_for(school)
    options = template["options"]
    profile = SchoolProfile.objects.filter(school=school).first()
    curricula = grades.curricula_for(class_group, term)
    grade_rows, predicates = grades.sheet(class_group, term, curricula, version)
    homeroom_rows = {row["id"]: row for row in homeroom.sheet(class_group, term)}

    archive = services.archive_of(class_group, term)
    report_date = services.report_date_of(class_group, term)
    headmaster = None
    found = services.signatory_on(school, options["headmaster_position"], report_date)
    if found:
        headmaster = person(found.name, found.id_label, found.id_number)
    teacher = class_group.homeroom_teacher
    signer = person(teacher.full_name, options["teacher_id_label"], teacher.nip) if teacher else None
    if archive and archive.homeroom_name:
        signer = person(archive.homeroom_name, options["teacher_id_label"], archive.homeroom_number)
    wanted = {int(i) for i in student_ids} if student_ids else None

    students = []
    for row in grade_rows:
        if wanted is not None and row["id"] not in wanted:
            continue
        groups = []
        for curriculum in curricula:
            if not groups or groups[-1]["id"] != curriculum.subject_group_id:
                groups.append(
                    {"id": curriculum.subject_group_id, "name": curriculum.subject_group.name, "subjects": []}
                )
            cell = row["cells"][str(curriculum.id)]
            groups[-1]["subjects"].append(
                {"name": curriculum.subject.name, "score": cell["score"], "description": cell["description"]}
            )
        extra = homeroom_rows.get(row["id"], {})
        students.append(
            {
                "id": row["id"],
                "full_name": row["full_name"],
                "nis": row["nis"],
                "nisn": row["nisn"],
                "groups": groups,
                "co_curricular": extra.get("co_curricular", ""),
                "extras": [
                    {"name": e["name"], "description": e["description"]} for e in extra.get("extras", [])
                ],
                # Ketidakhadiran kosong dicetak 0 Hari (sama dengan file Excel)
                "sick": extra.get("sick") or 0,
                "permit": extra.get("permit") or 0,
                "absent": extra.get("absent") or 0,
                "homeroom_note": extra.get("homeroom_note", ""),
            }
        )

    return {
        "version": version,
        "template": template,
        "final": locks.state_of(class_group, term) == ReportState.FINAL,
        "school": {"name": profile.name if profile else school.name, "address": school_address(profile)},
        "class_group": {"id": class_group.id, "name": class_group.name, "phase": class_group.phase},
        "term": {"id": term.id, "academic_year": term.academic_year, "semester": term.semester},
        "semester_number": services.semester_number(class_group, term),
        "place_date": ", ".join(
            p for p in (profile.signing_city if profile else "", long_date(report_date)) if p
        ),
        "homeroom": signer,
        "headmaster": headmaster,
        "students": students,
        # hanya untuk rapor digital di layar; tidak ikut sidik dokumen
        "predicates": [
            {"name": p.name, "min_score": p.min_score, "max_score": p.max_score} for p in predicates
        ],
    }
