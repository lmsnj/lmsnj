"""Validasi otomatis sebelum rapor rombel dikunci (RPT-H01..H03).

Hasil dibagi tiga: Lolos (tanpa masalah), Peringatan (tidak memblokir, harus dikonfirmasi Waka Kurikulum), dan
Harus diperbaiki (memblokir Ajukan & Validasi). Dicek ulang setiap kali dibuka, jadi selalu mengikuti data terbaru.
Setiap masalah membawa `code` tetap (untuk konfirmasi peringatan) dan `link` ke layar perbaikan."""

from collections import Counter

from apps.school_settings.services import get_setting

from . import grades, homeroom, printing, services, students
from .leger import long_date
from .models import GradeSource, Student

BLOCKER = "blocker"
WARNING = "warning"
LOW_SCORE = 50  # nilai di bawah ini = peringatan (batas bawah predikat "Baik" bawaan)


def issue(level, code, message, link, student=None):
    return {"level": level, "code": code, "message": message, "link": link, "student": student}


def check(class_group, term):
    school = class_group.school
    headmaster = printing.template_for(school)["options"]["headmaster_position"]
    result = []
    members = grades.members_of(class_group, term)
    curricula = grades.curricula_for(class_group, term)
    if not members:
        result.append(issue(BLOCKER, "no_members", "Rombel belum punya anggota.",
                            {"tab": "pengaturan", "bagian": "rombel"}))  # fmt: skip
    if not curricula:
        result.append(issue(BLOCKER, "no_curricula",
                            f"Struktur kurikulum semester {services.semester_number(class_group, term)} masih kosong.",
                            {"tab": "pengaturan", "bagian": "kurikulum"}))  # fmt: skip
    if class_group.homeroom_teacher_id is None:
        result.append(issue(BLOCKER, "no_homeroom", "Wali kelas rombel belum diisi.",
                            {"tab": "pengaturan", "bagian": "rombel"}))  # fmt: skip
    report_date = services.term_report_date(term)
    if report_date is None:
        result.append(issue(BLOCKER, "no_report_date", "Tanggal rapor semester ini belum diisi.",
                            {"tab": "pengaturan", "bagian": "semester"}))  # fmt: skip
    elif services.signatory_on(school, headmaster, report_date) is None:
        result.append(issue(BLOCKER, "no_headmaster",
                            f"Belum ada penanda tangan berjabatan {headmaster} pada tanggal rapor (Penanda Tangan).",
                            {"tab": "pengaturan", "bagian": "penanda-tangan"}))  # fmt: skip
    if report_date and not term.report_date:
        # tanggal ikut di kode: konfirmasi Waka Kurikulum gugur bila tanggal otomatisnya berubah
        result.append(issue(WARNING, f"auto_report_date:{report_date}",
                            f"Tanggal rapor belum diisi admin; dipakai {long_date(report_date)} mengikuti tahun lalu.",
                            {"tab": "pengaturan", "bagian": "semester"}))  # fmt: skip

    result += _grade_issues(class_group, term, curricula)
    result += _homeroom_issues(class_group, term)
    result += _student_issues(school, members)
    return result


def _grade_issues(class_group, term, curricula):
    result = []
    rows, _ = grades.sheet(class_group, term, curricula)
    top = get_setting(class_group.school, "rapor.nilai_tertinggi")
    for curriculum in curricula:
        key = str(curriculum.id)
        missing = [r["full_name"] for r in rows if r["cells"][key]["score"] is None]
        if missing:
            result.append(issue(BLOCKER, f"missing_grade:{curriculum.id}",
                                f"{curriculum.subject.name}: {len(missing)} siswa belum dinilai ({_names(missing)}).",
                                {"tab": "nilai"}))  # fmt: skip
        no_text = [r["full_name"] for r in rows
                   if r["cells"][key]["score"] is not None and not r["cells"][key]["description"]]  # fmt: skip
        above = [r["full_name"] for r in rows if (r["cells"][key]["official_score"] or 0) > top]
        if above:
            result.append(issue(WARNING, f"above_max:{curriculum.id}:{len(above)}",
                                f"{curriculum.subject.name}: nilai rapor di atas {top} untuk {len(above)} siswa "
                                f"({_names(above)}). Olah lewat Form Nilai Guru.",
                                {"tab": "nilai"}))  # fmt: skip
        if no_text:
            result.append(issue(BLOCKER, f"missing_description:{curriculum.id}",
                                f"{curriculum.subject.name}: deskripsi capaian kosong untuk {len(no_text)} siswa "
                                f"({_names(no_text)}). Lengkapi Bank Deskripsi atau tulis deskripsi.",
                                {"tab": "pengaturan", "bagian": "deskripsi"}))  # fmt: skip
        for row in rows:
            cell = row["cells"][key]
            if cell["score"] is not None and cell["score"] < LOW_SCORE:
                result.append(issue(WARNING, f"low_score:{row['id']}:{curriculum.id}:{cell['score']}",
                                    f"{row['full_name']} – {curriculum.subject.name}: nilai {cell['score']} di bawah {LOW_SCORE}.",
                                    {"tab": "nilai"}, row["id"]))  # fmt: skip
            # nilai dari Form Nilai Guru memang olahan guru, jadi bukan hal yang perlu dikonfirmasi satu per satu
            if cell["is_overridden"] and cell["source"] != GradeSource.FORM:
                result.append(issue(WARNING, f"overridden:{row['id']}:{curriculum.id}:{cell['score']}",
                                    f"{row['full_name']} – {curriculum.subject.name}: nilai diubah manual "
                                    f"({cell['lms_score']} dari LMS menjadi {cell['score']}).",
                                    {"tab": "nilai"}, row["id"]))  # fmt: skip
    return result


def _homeroom_issues(class_group, term):
    result = []
    rows = homeroom.sheet(class_group, term)
    no_co = [r["full_name"] for r in rows if not r["co_curricular"]]
    if no_co:
        result.append(issue(BLOCKER, "missing_co_curricular",
                            f"Kokurikuler kosong untuk {len(no_co)} siswa ({_names(no_co)}).",
                            {"tab": "wali-kelas"}))  # fmt: skip
    no_days = [r["full_name"] for r in rows if all(r[f] is None for f in ("sick", "permit", "absent"))]
    if no_days:
        result.append(issue(WARNING, f"missing_attendance:{len(no_days)}",
                            f"Ketidakhadiran belum diisi untuk {len(no_days)} siswa ({_names(no_days)}); akan dicetak 0 Hari.",
                            {"tab": "wali-kelas"}))  # fmt: skip
    no_note = [r["full_name"] for r in rows if not r["homeroom_note"]]
    if no_note:
        result.append(issue(WARNING, f"missing_note:{len(no_note)}",
                            f"Catatan wali kelas kosong untuk {len(no_note)} siswa ({_names(no_note)}).",
                            {"tab": "wali-kelas"}))  # fmt: skip
    return result


def _student_issues(school, members):
    result = []
    others = Student.objects.filter(school=school)
    nisn_count = Counter(n for n in others.exclude(nisn="").values_list("nisn", flat=True))
    nis_count = Counter(students.nis_key(n) for n in others.exclude(nis="").values_list("nis", flat=True))
    for member in members:
        student = member.student
        link = {"tab": "buku-induk", "student": student.id}
        if not student.nisn or not student.nis:
            missing = " dan ".join(
                x for x, v in (("NISN", student.nisn), ("nomor induk", student.nis)) if not v
            )
            result.append(issue(BLOCKER, f"student_incomplete:{student.id}",
                                f"Buku induk {student.full_name}: {missing} belum diisi.", link, student.id))  # fmt: skip
        if student.nisn and nisn_count[student.nisn] > 1:
            result.append(issue(BLOCKER, f"duplicate_nisn:{student.id}",
                                f"NISN {student.nisn} ({student.full_name}) dipakai {nisn_count[student.nisn]} siswa.",
                                link, student.id))  # fmt: skip
        key = students.nis_key(student.nis)
        if key and nis_count[key] > 1:
            result.append(issue(BLOCKER, f"duplicate_nis:{student.id}",
                                f"Nomor induk {key} ({student.full_name}) dipakai {nis_count[key]} siswa.",
                                link, student.id))  # fmt: skip
    return result


def _names(names, limit=3):
    shown = ", ".join(names[:limit])
    return shown + (f", dan {len(names) - limit} lainnya" if len(names) > limit else "")


def summarize(issues):
    blockers = [i for i in issues if i["level"] == BLOCKER]
    warnings = [i for i in issues if i["level"] == WARNING]
    return {
        "result": "blocked" if blockers else ("warning" if warnings else "passed"),
        "blockers": len(blockers),
        "warnings": len(warnings),
    }
