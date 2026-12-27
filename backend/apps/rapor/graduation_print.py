"""Data cetak dokumen kelulusan (Tahap 3 langkah 3b), mengikuti sheet file rapor lama:

- Transkrip Rapor (sheet TRANSKRIP RAPOR): Nama, NISN, Nama Sekolah, Alamat | Kelas, Tahun Pelajaran; nilai Smt. 1..n
  dikelompokkan per tahun ajaran (dihitung dari tahun masuk) + Rata Rata (bulat) per mapel.
- Transkrip Nilai (sheet TRANSKRIP NILAI): Nomor; Satuan Pendidikan, NPSN, Nama, TTL, NISN, Nomor Ijazah, Tanggal
  Kelulusan; nilai akhir per mapel per kelompok (2 desimal) + Rata-Rata.
- SKL: Nomor surat, narasi pembuka, identitas, narasi kriteria, LULUS / TIDAK LULUS (yang tidak berlaku dicoret),
  nilai akhir + Rata-Rata, narasi penutup.
Tanda tangan: Kepala Sekolah yang menjabat pada tanggal dokumen (tanggal dokumen siswa, cadangan tanggal kelulusan).
Teks tetap, format nomor, kertas: Template Cetak jenis dokumen itu (`printing.py`)."""

from apps.monitoring.letters import letterhead_data

from . import graduation, printing, services
from .leger import long_date
from .models import (
    AcademicTerm,
    Graduation,
    GraduationStatus,
    Promotion,
    PromotionStatus,
    SchoolProfile,
    Student,
)
from .report_print import person, school_address

KINDS = {
    "transkrip-rapor": printing.TRANSKRIP_RAPOR,
    "transkrip-nilai": printing.TRANSKRIP_NILAI,
    "skl": printing.SKL,
    "hasil-belajar": printing.HASIL_BELAJAR,
}


def fill(text, values):
    for name, value in values.items():
        text = text.replace("{" + name + "}", value or "")
    return text


def birth_text(student):
    parts = [student.birth_place, long_date(student.birth_date)]
    return ", ".join(p for p in parts if p)


def class_label(class_group):
    """ "XII Rekayasa Perangkat Lunak (RPL)" seperti isian Kelas di SKL lama."""
    program = class_group.program
    return f"{class_group.grade} {program.concentration} ({program.code})".strip()


def build(class_group, kind, student_ids=None, version="resmi"):
    school = class_group.school
    document_type = KINDS[kind]
    template = printing.template_for(school, document_type)
    options = dict(template["options"])
    profile = SchoolProfile.objects.filter(school=school).first()
    school_name = profile.name if profile else school.name
    data = graduation.tabulation(class_group, version)
    wanted = {int(i) for i in student_ids} if student_ids else None
    rows = [r for r in data["students"] if wanted is None or r["id"] in wanted]
    students = {s.id: s for s in Student.objects.filter(pk__in=[r["id"] for r in rows])}
    signers = {}

    def headmaster_on(day):
        if day not in signers:
            found = services.signatory_on(school, options["headmaster_position"], day)
            signers[day] = person(found.name, found.id_label, found.id_number) if found else None
        return signers[day]

    # Hasil Belajar: keputusan kenaikan tiap tahun ajaran; tanggal tanda tangan cadangan = tanggal rapor terakhir rombel
    promotions = {}
    for item in Promotion.objects.filter(student_id__in=list(students)).select_related("class_group"):
        promotions[(item.student_id, item.class_group.academic_year)] = item.status
    archived = (
        class_group.archives.filter(report_date__isnull=False)
        .order_by("-term__semester")
        .values_list("report_date", flat=True)
        .first()
    )
    last_report = archived or (
        AcademicTerm.objects.filter(
            school=school, academic_year=class_group.academic_year, report_date__isnull=False
        )
        .order_by("-semester")
        .values_list("report_date", flat=True)
        .first()
    )
    passed = dict(
        Graduation.objects.filter(student_id__in=list(students)).values_list("student_id", "status")
    )

    groups = []
    for subject in data["subjects"]:
        if not groups or groups[-1]["id"] != subject["group_id"]:
            groups.append({"id": subject["group_id"], "name": subject["group_name"], "subjects": []})
        groups[-1]["subjects"].append({"id": subject["id"], "name": subject["name"]})

    out = []
    for row in rows:
        student = students[row["id"]]
        day = row["issued_on"] or row["graduation_date"]
        if kind == "hasil-belajar":
            day = day or last_report
        values = {
            "sekolah": school_name,
            "npsn": profile.npsn if profile else "",
            "tahun_ajaran": class_group.academic_year,
            "tanggal_lulus": long_date(row["graduation_date"]),
        }
        by_subject = {item["subject_id"]: item for item in row["transcript"]["subjects"]}
        start = row["entry_year"]
        out.append(
            {
                "id": row["id"],
                "full_name": row["full_name"],
                "nis": row["nis"],
                "nisn": row["nisn"],
                "birth": birth_text(student),
                "status": row["status"],
                "status_label": GraduationStatus(row["status"]).label if row["status"] else "",
                "graduation_date": long_date(row["graduation_date"]),
                "certificate_number": row["certificate_number"],
                "number": row["transcript_number"] if kind == "transkrip-nilai" else row["letter_number"],
                "years": [year_of(start, n) for n in range(1, data["semesters"] + 1, 2)],
                "decisions": decisions(row["id"], start, data["semesters"], promotions, passed),
                "extras": extra_rows(row),
                "absences": row["absences"],
                "scores": {str(sid): item for sid, item in by_subject.items()},
                "average_text": row["transcript"]["average_text"],
                "average_round": row["transcript"]["average_round"],
                "texts": {k: fill(options[k], values) for k in ("title", "opening", "criteria", "closing")
                          if k in options},  # fmt: skip
                "place_date": ", ".join(
                    p for p in (profile.signing_city if profile else "", long_date(day)) if p
                ),
                "headmaster": headmaster_on(day),
                # Transkrip Nilai & SKL resmi bila status sudah ditetapkan (selain itu bertanda DRAF);
                # Transkrip Rapor & Hasil Belajar hanya rekap nilai sehingga tidak bergantung pada status.
                "draft": kind in ("transkrip-nilai", "skl") and not row["status"],
            }
        )
    return {
        "version": version,
        "template": template,
        "kind": kind,
        "final": all(not s["draft"] for s in out),
        "school": {"name": school_name, "npsn": profile.npsn if profile else "",
                   "address": school_address(profile)},  # fmt: skip
        "class_group": {"id": class_group.id, "name": class_group.name, "label": class_label(class_group),
                        "academic_year": class_group.academic_year},  # fmt: skip
        # isi kop selalu dikirim agar pilihan kop di halaman cetak bisa diganti tanpa memuat ulang
        "letterhead": letterhead_data(school),
        "semesters": data["semesters"],
        "groups": groups,
        "students": out,
    }


def decisions(student_id, start, semesters, promotions, passed):
    """Baris KENAIKAN / KELULUSAN Hasil Belajar: per tahun ajaran {kind: naik|lulus, status yes|no|""}. Tahun terakhir
    = kelulusan siswa itu (data Kelulusan), dari rombel mana pun dokumen dicetak."""
    years = (semesters + 1) // 2
    result = []
    for index in range(years):
        year = year_of(start, index * 2 + 1)
        if index == years - 1:
            status = passed.get(student_id, "")
            result.append({"kind": "lulus", "status": {"lulus": "yes", "tidak_lulus": "no"}.get(status, "")})
        else:
            status = promotions.get((student_id, year), "")
            result.append({"kind": "naik", "status": {PromotionStatus.PROMOTED: "yes",
                                                      PromotionStatus.HELD_BACK: "no"}.get(status, "")})  # fmt: skip
    return result


def extra_rows(row):
    """Ekstrakurikuler Hasil Belajar: satu baris per ekskul, nilai per semester ke-n."""
    rows = {}
    for number, items in sorted(row["extras"].items(), key=lambda item: int(item[0])):
        for item in items:
            rows.setdefault(item["name"], {"name": item["name"], "scores": {}})["scores"][number] = item[
                "score"
            ]
    return list(rows.values())


def year_of(start, number):
    return graduation.year_of_semester(start, number)
