"""Kelulusan, leger tabulasi, dan nilai akhir (Tahap 3 langkah 3b: RPT-D05 kelulusan, F02, F03, F04).

- Nilai per semester diambil dari nilai rapor (`rpt_grade`) lewat semester ke-n kurikulumnya, jadi transkrip selalu
  sama dengan leger semester. Siswa yang mengulang semester memakai nilai semester TERBARU.
- Daftar mapel = semua mapel di Struktur Kurikulum jurusan rombel (semester 1..akhir), ditambah mapel yang pernah
  dinilai; mapel yang tidak diajarkan di suatu semester tetap tampil dengan sel kosong (RPT-A07).
- Nilai akhir mapel (F04) = rata-rata semester yang ADA nilainya (seperti AVERAGE Excel), tanpa pembulatan;
  dicetak 2 desimal berkoma (85,83). Rata-rata seluruh mapel = rata-rata nilai akhir tiap mapel (rumus LEGER NILAI).
- Nomor transkrip & SKL bisa dibuat berurutan dari format di Template Cetak ({urut}, {bulan}, {bulan_romawi},
  {tahun}) atau diisi manual; nomor ijazah diisi manual / impor (nomornya dari pemerintah).
"""

from collections import Counter, defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from . import grades, printing, services, students
from .models import (
    AuditLog,
    ClassMember,
    ClassSubjectExclusion,
    Curriculum,
    Graduation,
    GraduationStatus,
    ReportArchive,
    ReportGrade,
    SemesterRecord,
    StudentExtra,
    StudentStatus,
)

NUMBER_FIELDS = {
    "certificate_number": "Nomor ijazah",
    "transcript_number": "Nomor transkrip",
    "letter_number": "Nomor SKL",
}
DATE_FIELDS = {"graduation_date": "Tanggal kelulusan", "issued_on": "Tanggal dokumen"}
GENERATED = {"transcript_number": printing.TRANSKRIP_NILAI, "letter_number": printing.SKL}
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]


# --- Angka ---


def decimal_text(value, places=2):
    """85.8333 -> "85,83" (setengah ke atas, koma desimal). None -> ""."""
    if value is None:
        return ""
    step = Decimal(1).scaleb(-places)
    return str(Decimal(str(value)).quantize(step, rounding=ROUND_HALF_UP)).replace(".", ",")


def total_semesters(school):
    return 2 * len(school.grades)


def is_final_grade(class_group):
    """Data kelulusan hanya untuk rombel tingkat terakhir jenjang (SMK: XII)."""
    levels = list(class_group.school.grades)
    return bool(levels) and class_group.grade == levels[-1]


def entry_year(student, class_group):
    """Tahun masuk: dari buku induk, atau dihitung dari tahun ajaran & tingkat rombel."""
    if student.entry_year:
        return student.entry_year
    return int(class_group.academic_year[:4]) - services.grade_index(class_group.school, class_group.grade)


def year_of_semester(start, number):
    """Tahun ajaran semester ke-n angkatan `start`: 2024 smt 3 -> "2025/2026" (label tidak diketik, RPT-A03)."""
    first = start + (number - 1) // 2
    return f"{first}/{first + 1}"


# --- Mapel & nilai lintas semester ---


def subjects_for(class_group, grade_rows):
    """Mapel transkrip berurutan: kelompok mapel, lalu semester pertama mapel itu muncul, lalu urutan kurikulum."""
    last = total_semesters(class_group.school)
    start = int(class_group.academic_year[:4]) - services.grade_index(class_group.school, class_group.grade)
    years = defaultdict(set)
    structure = Curriculum.objects.filter(program=class_group.program, semester_number__lte=last)
    for number, year in structure.values_list("semester_number", "academic_year"):
        years[number].add(year)
    # semester yang nilainya dari arsip rapor lama hanya memakai mapel yang bernilai (ditambahkan dari grade_rows)
    archived = set(
        ReportArchive.objects.filter(class_group__in={g.class_group_id for g in grade_rows}).values_list(
            "class_group_id", "term_id"
        )
    )
    from_archive = {
        g.curriculum.semester_number for g in grade_rows if (g.class_group_id, g.term_id) in archived
    }
    curricula = []
    for number in sorted(set(years) - from_archive):
        year = year_of_semester(start, number)
        # tahun yang strukturnya belum pernah diisi: pakai struktur terbaru agar mapelnya tidak hilang dari transkrip
        year = year if year in years[number] else max(years[number])
        curricula += structure.filter(semester_number=number, academic_year=year).select_related(
            "subject", "subject_group"
        )
    # mapel yang tidak diikuti rombel (RPT-A11) hanya masuk transkrip jika ada siswa yang bernilai (dari grade_rows)
    excluded = {
        (services.grade_index(class_group.school, e.class_group.grade) * 2 + e.semester, e.subject_id)
        for e in ClassSubjectExclusion.objects.filter(
            class_group__in={class_group.id, *(g.class_group_id for g in grade_rows)}
        ).select_related("class_group")
    }
    curricula = [c for c in curricula if (c.semester_number, c.subject_id) not in excluded]
    known = {c.id for c in curricula}
    curricula += [g.curriculum for g in grade_rows if g.curriculum_id not in known]
    found = {}
    for c in sorted(curricula, key=lambda c: (c.semester_number, c.order, c.id)):
        if c.subject_id not in found:
            group = c.subject_group
            found[c.subject_id] = {
                "id": c.subject_id,
                "name": c.subject.name,
                "code": c.leger_code or c.subject.code,
                "group_id": group.id,
                "group_name": group.name,
                "sort": (group.order, group.id, c.semester_number, c.order, c.subject.name),
            }
    return sorted(found.values(), key=lambda s: s["sort"])


def score_rows(student_ids, last, version="resmi"):
    """{siswa: {mapel: {semester ke-n: nilai}}}. Urut tahun ajaran naik: semester ulangan menimpa yang lama.
    `version` = "resmi" (nilai rapor resmi) atau "murni" (nilai asli), RPT-I02."""
    field = "official_score" if version == "resmi" else "score"
    rows = (
        ReportGrade.objects.followed()
        .filter(student_id__in=student_ids, **{f"{field}__isnull": False})
        .select_related("curriculum__subject", "curriculum__subject_group", "term")
        .order_by("term__academic_year", "term__semester", "id")
    )
    table = {}
    grade_list = list(rows)
    for grade in grade_list:
        number = grade.curriculum.semester_number
        if number > last:
            continue
        table.setdefault(grade.student_id, {}).setdefault(grade.curriculum.subject_id, {})[number] = getattr(
            grade, field
        )
    return table, grade_list


def transcript(scores, subjects, last):
    """Nilai satu siswa: per mapel {semesters: {n: nilai}, final (tanpa pembulatan), final_text, final_round},
    + average (rata-rata nilai akhir) dan missing (mapel tanpa nilai sama sekali)."""
    items, finals = [], []
    for subject in subjects:
        per_semester = scores.get(subject["id"], {})
        final = grades.exact_average([per_semester.get(n) for n in range(1, last + 1)])
        if final is not None:
            finals.append(final)
        items.append(
            {
                "subject_id": subject["id"],
                "semesters": {str(n): per_semester.get(n) for n in range(1, last + 1)},
                "final": final,
                "final_text": decimal_text(final),
                "final_round": grades.round_score(final) if final is not None else None,
            }
        )
    average = grades.exact_average(finals)
    return {
        "subjects": items,
        "average": average,
        "average_text": decimal_text(average),
        "average_round": grades.round_score(average) if average is not None else None,
        "missing": sum(1 for item in items if item["final"] is None),
    }


def semester_extras(class_group, student_ids, last):
    """Ekstrakurikuler & ketidakhadiran per semester ke-n: ({siswa: {n: [ekskul]}}, {siswa: {n: (S, I, A)}})."""
    groups = {}
    for member in ClassMember.objects.filter(student_id__in=student_ids).select_related(
        "class_group__school"
    ):
        groups[(member.student_id, member.class_group.academic_year)] = member.class_group

    def number_of(student_id, group, term):
        group = group or groups.get((student_id, term.academic_year))
        if group is None:
            return None
        try:
            number = services.semester_number(group, term)
        except ValidationError:
            return None
        return number if 1 <= number <= last else None

    extras, absences = {}, {}
    for record in SemesterRecord.objects.filter(student_id__in=student_ids).select_related(
        "class_group__school", "term"
    ):
        number = number_of(record.student_id, record.class_group, record.term)
        if number:
            absences.setdefault(record.student_id, {})[number] = (record.sick, record.permit, record.absent)
    for extra in (
        StudentExtra.objects.filter(student_id__in=student_ids)
        .select_related("extracurricular", "term")
        .order_by("order", "id")
    ):
        number = number_of(extra.student_id, None, extra.term)
        if number:
            extras.setdefault(extra.student_id, {}).setdefault(number, []).append(
                {"name": extra.extracurricular.name, "score": extra.score}
            )
    return extras, absences


# --- Lembar kelulusan satu rombel ---


def members_with_graduation(class_group):
    members = grades.members_of(class_group, whole_year=True)
    found = {g.student_id: g for g in Graduation.objects.filter(student__in=[m.student for m in members])}
    return members, found


def tabulation(class_group, version="resmi"):
    """Data Leger Tabulasi + lembar kelulusan: mapel, semester, dan per siswa nilai, data kelulusan, ekskul,
    ketidakhadiran."""
    last = total_semesters(class_group.school)
    members, found = members_with_graduation(class_group)
    ids = [m.student_id for m in members]
    table, grade_list = score_rows(ids, last, version)
    subjects = subjects_for(class_group, grade_list)
    extras, absences = semester_extras(class_group, ids, last)
    rows = []
    for member in members:
        student = member.student
        record = found.get(student.id) or Graduation(student=student)
        rows.append(
            {
                "id": student.id,
                "number": member.number,
                "full_name": student.full_name,
                "nis": student.nis,
                "nisn": student.nisn,
                "status": record.status,
                "graduation_date": record.graduation_date,
                "issued_on": record.issued_on,
                "certificate_number": record.certificate_number,
                "transcript_number": record.transcript_number,
                "letter_number": record.letter_number,
                "entry_year": entry_year(student, class_group),
                "transcript": transcript(table.get(student.id, {}), subjects, last),
                "extras": {str(n): items for n, items in extras.get(student.id, {}).items()},
                "absences": {str(n): list(v) for n, v in absences.get(student.id, {}).items()},
            }
        )
    return {"version": version, "semesters": last, "subjects": [{k: v for k, v in s.items() if k != "sort"} for s in subjects],
            "students": rows}  # fmt: skip


def most_common(values):
    values = [v for v in values if v]
    return Counter(values).most_common(1)[0][0] if values else None


# --- Simpan ---


def _clean_date(value, label, name):
    if value in (None, ""):
        return None
    try:
        return students.clean_date(value)
    except ValueError as error:
        raise ValidationError({"records": [f"{name}: {label}: {error}"]})


def check_unique_numbers(school, values):
    """values: {(field, nomor): id siswa}. Nomor yang sama di siswa lain (file ini atau data tersimpan) ditolak."""
    errors = []
    for field, label in NUMBER_FIELDS.items():
        numbers = {number: sid for (f, number), sid in values.items() if f == field and number}
        if not numbers:
            continue
        clash = (
            Graduation.objects.filter(school=school, **{f"{field}__in": list(numbers)})
            .select_related("student")
            .values_list(field, "student_id", "student__full_name")
        )
        for number, student_id, name in clash:
            if numbers.get(number) != student_id:
                errors.append(f"{label} {number} sudah dipakai {name}.")
    return errors


@transaction.atomic
def save_records(class_group, records, user, full=True):
    """records: [{student, status?, graduation_date?, issued_on?, certificate_number?, transcript_number?,
    letter_number?}] (semua atau tidak sama sekali). `full` = boleh mengubah tanggal & nomor (admin / Waka Kurikulum);
    wali kelas hanya status. Isian yang tidak dikirim tidak diubah."""
    if not is_final_grade(class_group):
        raise ValidationError({"detail": "Data kelulusan hanya untuk rombel tingkat akhir."})
    if not isinstance(records, list):
        raise ValidationError({"records": ["Format data tidak dikenal."]})
    members, found = members_with_graduation(class_group)
    member_ids = {m.student_id: m.student for m in members}
    errors, changes, seen = [], [], {}
    for raw in records:
        student = member_ids.get(raw.get("student")) if isinstance(raw, dict) else None
        if student is None:
            errors.append("Ada siswa yang bukan anggota rombel ini.")
            continue
        record = found.get(student.id) or Graduation(school=class_group.school, student=student)
        before = {f: getattr(record, f) for f in ("status", *DATE_FIELDS, *NUMBER_FIELDS)}
        if "status" in raw:
            status = raw.get("status") or ""
            if status not in ("", *GraduationStatus.values):
                errors.append(f"{student.full_name}: status kelulusan tidak dikenal.")
                continue
            record.status = status
        restricted = [f for f in (*DATE_FIELDS, *NUMBER_FIELDS) if f in raw]
        if restricted and not full:
            changed = [f for f in restricted if str(raw.get(f) or "") != str(before[f] or "")]
            if changed:
                errors.append("Tanggal dan nomor kelulusan hanya diubah admin atau Waka Kurikulum.")
                continue
            restricted = []
        try:
            for field in restricted:
                if field in DATE_FIELDS:
                    setattr(record, field, _clean_date(raw.get(field), DATE_FIELDS[field], student.full_name))
                else:
                    value = students.text(raw.get(field))
                    if len(value) > 60:
                        raise ValidationError(
                            {
                                "records": [
                                    f"{student.full_name}: {NUMBER_FIELDS[field]} maksimal 60 karakter."
                                ]
                            }
                        )
                    setattr(record, field, value)
        except ValidationError as error:
            errors.extend(error.detail.get("records", []))
            continue
        for field in NUMBER_FIELDS:
            number = getattr(record, field)
            if number:
                other = seen.get((field, number))
                if other and other != student.id:
                    errors.append(f"{NUMBER_FIELDS[field]} {number} dipakai lebih dari satu siswa.")
                seen[(field, number)] = student.id
        after = {f: getattr(record, f) for f in before}
        if after != before or record.class_group_id != class_group.id:
            changes.append((record, before, after))
    errors += check_unique_numbers(class_group.school, seen)
    if errors:
        raise ValidationError({"records": sorted(set(errors), key=errors.index)})
    for record, before, after in changes:
        record.class_group = class_group
        record.updated_by = user
        record.save()
    if changes:
        AuditLog.objects.create(
            school=class_group.school, user=user, action="kelulusan", table="rpt_graduation",
            class_group=class_group, note=f"Data kelulusan {len(changes)} siswa diubah.",
            new_value=[{"student": r.student_id, **{k: str(v or "") for k, v in a.items() if v != b[k]}}
                       for r, b, a in changes],
        )  # fmt: skip
    return len(changes)


# --- Nomor berurutan ---


def format_number(pattern, sequence, day):
    """ "NJ-H/18/{urut}/A.IX/{bulan}.{tahun}", 54, Mei 2026 -> "NJ-H/18/054/A.IX/05.2026"."""
    return (
        pattern.replace("{urut}", f"{sequence:03d}")
        .replace("{bulan_romawi}", ROMAN[day.month - 1])
        .replace("{bulan}", f"{day.month:02d}")
        .replace("{tahun}", str(day.year))
    )


@transaction.atomic
def generate_numbers(class_group, field, start, user, overwrite=False, today=None):
    """Isi nomor transkrip / SKL berurutan (urutan nomor absen) dengan format Template Cetak. Bulan & tahun dari
    tanggal dokumen siswa (atau tanggal kelulusan, atau hari ini). Nomor yang sudah ada dilewati kecuali `overwrite`.
    """
    if field not in GENERATED:
        raise ValidationError({"field": "Pilih nomor transkrip atau nomor SKL."})
    try:
        start = int(start)
    except (TypeError, ValueError):
        start = 0
    if start < 1:
        raise ValidationError({"start": "Nomor urut awal diisi bilangan 1 atau lebih."})
    pattern = printing.template_for(class_group.school, GENERATED[field])["options"]["number_format"]
    members, found = members_with_graduation(class_group)
    records, sequence = [], start
    for member in members:
        record = found.get(member.student_id)
        if record and getattr(record, field) and not overwrite:
            continue
        day = (record and (record.issued_on or record.graduation_date)) or today or date.today()
        records.append({"student": member.student_id, field: format_number(pattern, sequence, day)})
        sequence += 1
    if not records:
        return 0
    return save_records(class_group, records, user, full=True)


def make_alumni(class_group, user):
    """RPT-H09: siswa berstatus Lulus di rombel tingkat akhir menjadi alumni (status buku induk "Lulus"); data tetap
    di buku induk & bisa dicari. Akun LMS tidak diubah. Mengembalikan jumlah siswa yang berubah."""
    if not is_final_grade(class_group):
        raise ValidationError({"detail": "Alumni hanya dari rombel tingkat akhir."})
    members, found = members_with_graduation(class_group)
    passed = [
        m.student for m in members if (g := found.get(m.student_id)) and g.status == GraduationStatus.PASSED
    ]
    changed = [s for s in passed if s.status != StudentStatus.GRADUATED]
    for student in changed:
        student.status = StudentStatus.GRADUATED
        student.save(update_fields=["status", "updated_at"])
    if changed:
        AuditLog.objects.create(school=class_group.school, user=user, action="alumni", table="rpt_student",
                                class_group=class_group, note=f"{len(changed)} siswa menjadi alumni.")  # fmt: skip
    return {"changed": len(changed), "passed": len(passed)}
