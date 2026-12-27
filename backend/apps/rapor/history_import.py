"""Impor rapor lama dari Excel (Tahap 2d, PRD bagian "Migrasi data").

Satu file = satu jurusan x angkatan (file rapor lama yang dipakai dari semester 1 sampai lulus). Yang dibaca:
- sheet "CAPAIAN SMT n": daftar mapel + kalimat capaian per predikat (-> Bank Deskripsi, termasuk Kokurikuler);
- sheet "LEGER SMT n": nilai + capaian tiap mapel, kokurikuler, ekskul, S/I/A, catatan wali kelas
  (-> nilai rapor & data wali kelas semester itu);
- sheet "DATA PESERTA DIDIK" (bila ada): pasangan nama -> NISN / nomor induk untuk mencocokkan siswa, karena leger
  hanya berisi nama.

Aturan:
- Mapel di LEGER dipasangkan dengan nama lengkap di CAPAIAN menurut URUTAN (kolom NO di CAPAIAN tidak selalu rapi).
  Mapel dicari di Struktur Kurikulum (singkatan leger / nama), lalu di Mata Pelajaran LMS (nama / kode); mapel yang
  tidak ada di LMS = error, kecuali `create_subjects` (mapel dibuat di Mata Pelajaran LMS dengan nama resmi rapor). Kolom mapel yang kosong untuk semua siswa = tidak diajarkan
  di semester itu, dilewati.
- Rapor tahun ajaran yang sudah lewat disimpan dengan struktur kurikulum ARSIP (`Curriculum.academic_year`), jadi mapel
  lama tidak muncul di rapor semester berjalan dan teks lama tidak berubah saat bank deskripsi sekarang diedit.
- Judul Kelas & Tahun Ajaran di sheet sering masih bawaan template. Jika nama file memuat angkatan ("[2024-2025] RAPOR
  DKV 2.xlsx"), tahun ajaran & kelas semester ke-n dihitung dari angkatan itu; yang berbeda dilaporkan.
- Nilai desimal = error, kecuali `round_scores` (dibulatkan 0,5 ke atas, setiap siswa dilaporkan).
- Siswa dicocokkan lewat NISN (dari DATA PESERTA DIDIK), lalu nomor induk + nama, lalu nama persis.
- Sheet yang masih template dilewati dengan keterangan: tahun ajarannya belum berjalan, atau hanya satu siswa yang
  bernilai (baris contoh).
- Data yang sudah ada TIDAK ditimpa: nilai dari LMS/manual yang berbeda, bank deskripsi yang berbeda, data wali kelas
  yang sudah terisi -> dilaporkan. Capaian siswa yang berbeda dari bank disimpan sebagai deskripsi editan, jadi teks
  rapor lama tetap persis.
- Semua atau tidak sama sekali per file: ada error = tidak ada yang disimpan. Mode periksa (dry run) menjalankan
  proses yang sama lalu membatalkannya.
- Setelah diproses, rata-rata nilai tiap siswa dibandingkan dengan kolom NILAI RATA-RATA di leger (selisih harus 0).
"""

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.academics.models import Subject
from apps.accounts.models import Role, User
from apps.common.excel import open_workbook

from . import grades, locks, services, student_import, students
from .lms_sync import PHASES, nice_name
from .models import (
    AcademicTerm,
    AttendanceSource,
    AuditLog,
    ClassGroup,
    ClassMember,
    Curriculum,
    DescriptionBank,
    Extracurricular,
    GradeSource,
    Predicate,
    Program,
    ReportArchive,
    ReportGrade,
    SemesterRecord,
    Student,
    StudentExtra,
    SubjectGroup,
)

LEGER_SHEET = re.compile(r"^\s*LEGER\s+SMT\s+(\d{1,2})\s*$", re.IGNORECASE)
CAPAIAN_SHEET = "CAPAIAN SMT {n}"
STUDENT_SHEET = "DATA PESERTA DIDIK"
MAX_ROWS = 400
LIST_LIMIT = 100
COHORT_FILE = re.compile(r"\[(\d{4})-(\d{4})\]\s*RAPOR\s+(.+?)\s*(?:\.xlsx)?$", re.IGNORECASE)
# Singkatan leger yang artinya berbeda tiap jurusan: mapelnya hanya boleh dikenali lewat nama lengkap
GENERIC_CODES = {"KK", "DDPK", "MP", "MLK", "KIK"}
TOLERANCE = 1e-6  # Excel menyimpan rata-rata dengan 8 desimal


def key(value):
    """Teks untuk dicocokkan: huruf besar, spasi dirapikan."""
    return " ".join(students.text(value).upper().split())


def tight(value):
    """Nama rombel tanpa tanda baca/spasi: "X-RPL" = "X RPL" = "xrpl"."""
    return re.sub(r"[^A-Z0-9]", "", key(value))


def same_text(a, b):
    return " ".join((a or "").split()) == " ".join((b or "").split())


def is_update_file(name):
    return "UPDATE" in (name or "").upper()


def read_signature(sheet):
    """(nama, nomor) wali kelas di bagian tanda tangan sheet "RAPOR SMT n"; tidak ditemukan = ("", "")."""
    rows = [list(r) for r in sheet.iter_rows(values_only=True, min_row=20, max_row=120)]
    for index, row in enumerate(rows):
        column = next((c for c, v in enumerate(row) if key(v).rstrip(",") == "WALI KELAS"), None)
        if column is None:
            continue
        below = [students.text(r[column]) for r in rows[index + 1 : index + 12] if len(r) > column]
        texts = [t for t in below if t and t.strip("._ ")]
        name = texts[0] if texts else ""
        match = re.search(r"(\d{5,})", texts[1]) if len(texts) > 1 else None
        return ("", "") if name.startswith("#") else (name[:150], match.group(1) if match else "")
    return "", ""


def bare_name(name):
    """Nama tanpa gelar di belakang koma, tanpa titik/spasi."""
    return student_import.letters((name or "").split(",")[0])


def same_person(a, b):
    """ "Moh. Contoh Guru R., S.Kom" = "Moh. Contoh Guru Rahman, S.Kom.": kata boleh disingkat satu huruf."""
    first, second = ([w for w in re.split(r"[\s.]+", key(n.split(",")[0])) if w] for n in (a, b))
    return len(first) == len(second) and all(
        x == y or (1 in (len(x), len(y)) and x[0] == y[0]) for x, y in zip(first, second)
    )


def subject_key(name):
    """Nama mapel tanpa tanda baca: "Kreativitas, Inovasi, dan X" = "Kreativitas, Inovasi dan X"."""
    return " ".join(re.sub(r"[^\w\s]", " ", key(name)).split())


def cohort_of(file_name):
    """ "UPDATE [2024-2025] RAPOR DKV 2.xlsx" -> (2024, "DKV 2"); tidak dikenali -> None."""
    match = COHORT_FILE.search(file_name or "")
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        return None
    return int(match.group(1)), match.group(3).upper()


def rounded_score(value):
    """Nilai desimal 0-100 -> bulat (0,5 ke atas); selain itu None."""
    if isinstance(value, float) and not value.is_integer() and 0 <= value <= 100:
        return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return None


def parse_score(value):
    """Sel nilai -> (nilai bulat atau None, pesan error)."""
    if value is None or isinstance(value, bool):
        return None, ""
    if isinstance(value, (int, float)):
        if float(value).is_integer() and 0 <= value <= 100:
            return int(value), ""
        return None, f"nilai {value} harus bilangan bulat 0-100"
    raw = students.text(value)
    if raw in ("", *students.BLANK_MARKS):
        return None, ""
    if re.fullmatch(r"\d{1,3}([.,]0+)?", raw) and int(re.split(r"[.,]", raw)[0]) <= 100:
        return int(re.split(r"[.,]", raw)[0]), ""
    return None, f"nilai {raw} harus bilangan bulat 0-100"


def parse_days(value):
    if value is None or students.text(value) in ("", *students.BLANK_MARKS):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool) and float(value).is_integer():
        return int(value) if 0 <= value <= 200 else None
    raw = students.text(value)
    return int(raw) if raw.isdigit() and int(raw) <= 200 else None


def header_values(rows, stop):
    """Baris label di atas tabel ("Kelas", "Semester", ...): {LABEL: nilai di kolom C}."""
    found = {}
    for row in rows[:stop]:
        label = key(row[0]) if row else ""
        if label and len(row) > 2:
            found[label] = row[2]
    return found


def find_table(rows, column_b_word):
    """Indeks baris judul tabel: kolom A = "NO" dan kolom B memuat kata tertentu."""
    for index, row in enumerate(rows[:20]):
        if len(row) > 1 and key(row[0]) == "NO" and column_b_word in key(row[1]):
            return index
    return None


# --- Membaca sheet ---


@dataclass
class LegerRow:
    number: int  # nomor baris Excel
    name: str
    scores: list
    descriptions: list
    average: float | None
    co_curricular: str
    extras: list
    sick: int | None
    permit: int | None
    absent: int | None
    note: str
    errors: list = field(default_factory=list)
    order: int | None = None  # kolom NO
    rounded: list = field(default_factory=list)  # nilai desimal yang dibulatkan

    @property
    def has_scores(self):
        return any(s is not None for s in self.scores)


def read_leger(sheet, round_scores=False):
    rows = [list(r) for r in sheet.iter_rows(values_only=True, max_row=MAX_ROWS)]
    head = find_table(rows, "NAMA")
    if head is None or head + 1 >= len(rows):
        raise ValueError("Judul tabel (NO, NAMA LENGKAP) tidak ditemukan.")
    info = header_values(rows, head)
    top = [key(v) for v in rows[head]]
    sub = [students.text(v) for v in rows[head + 1]]
    width = max(len(top), len(sub))
    top += [""] * (width - len(top))
    sub += [""] * (width - len(sub))
    if "NILAI RATA-RATA" not in top:
        raise ValueError("Kolom NILAI RATA-RATA tidak ditemukan.")
    average_col = top.index("NILAI RATA-RATA")
    subjects, group = [], ""
    for index in range(2, average_col, 2):
        group = top[index] or group
        if sub[index]:
            subjects.append({"code": sub[index], "group": group, "column": index})

    def column(label):
        return top.index(label) if label in top else None

    co_col, extra_col = column("KOKURIKULER"), column("EKSTRAKURIKULER")
    absence_col, note_col = column("KETIDAKHADIRAN"), column("CATATAN WALI KELAS")
    data = []
    for number, raw in enumerate(rows[head + 2 :], start=head + 3):
        raw = raw + [None] * (width - len(raw))
        if student_import.is_number_row(raw):
            continue
        name = students.text(raw[1])
        if not name:
            continue
        scores, descriptions, errors, rounded = [], [], [], []
        for item in subjects:
            score, error = parse_score(raw[item["column"]])
            if error and round_scores and rounded_score(raw[item["column"]]) is not None:
                score, error = rounded_score(raw[item["column"]]), ""
                rounded.append(f"{item['code']} {raw[item['column']]:.2f} -> {score}")
            if error:
                errors.append(f"{item['code']}: {error}")
            scores.append(score)
            descriptions.append(str(raw[item["column"] + 1] or "").strip())
        average = raw[average_col]
        data.append(
            LegerRow(
                number=number, name=name, scores=scores, descriptions=descriptions,
                average=float(average) if isinstance(average, (int, float)) else None,
                co_curricular=str(raw[co_col] or "").strip() if co_col is not None else "",
                extras=read_extras(raw, extra_col),
                sick=parse_days(raw[absence_col]) if absence_col is not None else None,
                permit=parse_days(raw[absence_col + 1]) if absence_col is not None else None,
                absent=parse_days(raw[absence_col + 2]) if absence_col is not None else None,
                note=read_note(raw[note_col]) if note_col is not None else "", errors=errors,
                order=int(raw[0]) if isinstance(raw[0], (int, float)) else None, rounded=rounded,
            )  # fmt: skip
        )
    return {
        "class_name": students.text(info.get("KELAS")),
        "phase": students.text(info.get("FASE")),
        "academic_year": students.text(info.get("TAHUN AJARAN")),
        "report_date": info.get("TANGGAL RAPOR"),
        "subjects": subjects,
        "rows": data,
    }


def read_note(value):
    """Catatan wali kelas; tulisan contoh template ("Catatan") dianggap kosong agar tidak tercetak di rapor."""
    note = str(value or "").strip()
    return "" if note.casefold() == "catatan" else note


def read_extras(raw, column):
    """Sel ekskul (nama, nilai, keterangan); lebih dari satu ekskul = satu baris per ekskul di sel yang sama."""
    if column is None or not students.text(raw[column]):
        return []
    names = [n.strip() for n in str(raw[column]).split("\n") if n.strip()]
    notes = str(raw[column + 2] or "").strip()
    if len(names) == 1:
        score, _ = parse_score(raw[column + 1])
        return [{"name": names[0], "score": score, "description": notes}]
    scores = str(raw[column + 1] or "").split("\n")
    note_lines = notes.split("\n")
    extras = []
    for index, name in enumerate(names):
        score, _ = parse_score(scores[index].strip() if index < len(scores) else None)
        description = note_lines[index].strip() if index < len(note_lines) else ""
        extras.append({"name": name, "score": score, "description": description})
    return extras


PREDICATE_LABEL = re.compile(r"^(.*?)\s*\(\s*(\d{1,3})\s*-\s*(\d{1,3})\s*\)\s*$")


def read_capaian(sheet):
    """{"program", "concentration", "predicates": [(nama, min, max)], "items": [(nama, [teks per predikat])],
    "co_curricular": [teks per predikat] atau None}."""
    rows = [list(r) for r in sheet.iter_rows(values_only=True, max_row=MAX_ROWS)]
    head = None
    for index, row in enumerate(rows[:20]):
        if row and key(row[0]) == "NO":
            head = index
            break
    if head is None or head + 1 >= len(rows):
        raise ValueError("Judul tabel (NO, MATA PELAJARAN, DESKRIPSI) tidak ditemukan.")
    info = header_values(rows, head)
    predicates, columns = [], []
    for index, label in enumerate(rows[head + 1]):
        match = PREDICATE_LABEL.match(students.text(label))
        if index >= 2 and match:
            predicates.append((match.group(1).strip(), int(match.group(2)), int(match.group(3))))
            columns.append(index)
    if not predicates:
        raise ValueError("Judul predikat (mis. SANGAT BAIK (80-100)) tidak ditemukan.")
    items, co_curricular = [], None
    for raw in rows[head + 2 :]:
        if student_import.is_number_row(raw):
            continue
        name = students.text(raw[1]) if len(raw) > 1 else ""
        if not name:
            continue
        texts = [str(raw[c] or "").strip() if c < len(raw) else "" for c in columns]
        if key(name) == "KOKURIKULER":
            co_curricular = texts
        else:
            items.append((name, texts))
    return {
        "program": students.text(info.get("PROGRAM KEAHLIAN")),
        "concentration": students.text(info.get("KONSENTRASI KEAHLIAN")),
        "predicates": predicates,
        "items": items,
        "co_curricular": co_curricular,
    }


def read_identities(workbook):
    """{NAMA: [{"nisn", "nis"}]} dari sheet DATA PESERTA DIDIK (kosong jika tidak ada)."""
    names = {s.title.strip().upper(): s for s in workbook.worksheets}
    sheet = names.get(STUDENT_SHEET)
    if sheet is None:
        return {}
    columns, rows, _ = student_import.read_sheet(sheet)
    found = {}
    for position, row in enumerate(rows or [], start=1):
        found.setdefault(key(row.values.get("full_name")), []).append(
            {"nisn": row.values.get("nisn") or "", "nis": row.values.get("nis") or "",
             "position": position, "name": row.values.get("full_name") or ""}  # fmt: skip
        )
    return found


def restore_names(rows, identities):
    """Nama "#REF!" (rumus rusak) dipulihkan lewat kolom NO, hanya jika NO semua baris lain cocok dengan DATA PESERTA
    DIDIK (urutan sheet itu tidak berubah)."""
    broken = [r for r in rows if r.name.startswith("#")]
    order = {i["position"]: i["name"] for items in identities.values() for i in items}
    others = [r for r in rows if not r.name.startswith("#")]
    if broken and others and all(key(order.get(r.order)) == key(r.name) for r in others):
        for row in broken:
            row.name = order.get(row.order) or row.name


# --- Proses ---


class Importer:
    def __init__(self, school, user, file_name, program_id=None, semesters=None, create_subjects=False,
                 round_scores=False):  # fmt: skip
        self.create_subjects, self.round_scores = create_subjects, round_scores
        self.cohort = cohort_of(file_name)
        self.created_subjects = []
        self.teachers = None
        self.school, self.user, self.file_name = school, user, file_name
        self.program_id, self.semesters = program_id, set(semesters or [])
        self.errors, self.warnings, self.sheets = [], [], []
        self.counts = {k: 0 for k in ("sheets", "students", "terms", "class_groups", "members", "curricula",
                                      "descriptions", "grades_created", "grades_updated", "grades_unchanged",
                                      "grades_kept", "records", "extras")}  # fmt: skip
        self.program = None
        self.predicates = None

    def error(self, sheet, text):
        self.errors.append(f"{sheet}: {text}")

    def warn(self, sheet, text):
        self.warnings.append(f"{sheet}: {text}")

    # -- tahun ajaran yang boleh diimpor: sampai tahun ajaran berjalan (lebih dari itu = template)
    def latest_year(self):
        active = services.active_term(self.school)
        if active:
            return active.start_year
        today = timezone.localdate()
        return today.year - 1 if today.month < 7 else today.year

    def run(self, workbook):
        identities = read_identities(workbook)
        sheets = {s.title.strip().upper(): s for s in workbook.worksheets}
        legers = []
        for sheet in workbook.worksheets:
            match = LEGER_SHEET.match(sheet.title)
            if match and (not self.semesters or int(match.group(1)) in self.semesters):
                legers.append((int(match.group(1)), sheet))
        if not legers:
            raise ValidationError({"file": "Sheet LEGER SMT 1-6 tidak ditemukan. Pilih file rapor lama."})
        for number, sheet in sorted(legers, key=lambda x: x[0]):
            capaian = sheets.get(CAPAIAN_SHEET.format(n=number))
            self.import_semester(number, sheet, capaian, identities, sheets.get(f"RAPOR SMT {number}"))

    def import_semester(self, number, sheet, capaian_sheet, identities, report_sheet=None):
        title = sheet.title.strip()
        report = {"sheet": title, "semester": number, "status": "imported", "reason": "", "mismatches": []}
        self.sheets.append(report)
        try:
            leger = read_leger(sheet, self.round_scores)
            capaian = read_capaian(capaian_sheet) if capaian_sheet is not None else None
        except ValueError as error:
            report.update(status="error", reason=str(error))
            self.error(title, str(error))
            return
        self.fix_header(title, number, leger)
        restore_names(leger["rows"], identities)
        year = leger["academic_year"]
        report.update(academic_year=year, class_name=leger["class_name"], students=len(leger["rows"]))
        filled = [row for row in leger["rows"] if row.has_scores]
        if not re.fullmatch(r"\d{4}/\d{4}", year) or int(year[5:]) != int(year[:4]) + 1:
            report.update(status="error", reason=f"Tahun ajaran '{year}' tidak valid (contoh 2025/2026).")
            self.error(title, report["reason"])
            return
        if int(year[:4]) > self.latest_year():
            report.update(
                status="skipped", reason=f"Tahun ajaran {year} belum berjalan (sheet masih template)."
            )
            return
        if not filled:
            report.update(status="skipped", reason="Belum ada nilai.")
            return
        if len(filled) == 1 and len(leger["rows"]) > 1:
            report.update(status="skipped", reason="Baru satu siswa yang bernilai (baris contoh template).")
            return
        if capaian is None:
            self.warn(
                title, f"Sheet {CAPAIAN_SHEET.format(n=number)} tidak ada; bank deskripsi tidak diimpor."
            )
        for row in leger["rows"]:
            for text in row.errors:
                self.error(title, f"baris {row.number} ({row.name}) {text}")
            if row.rounded:
                self.warn(title, f"{row.name}: nilai desimal dibulatkan ({'; '.join(row.rounded)}).")
        self.counts["sheets"] += 1
        program = self.resolve_program(title, leger, capaian)
        if program is None:
            report.update(status="error", reason="Program keahlian tidak dikenali.")
            return
        report["program"] = program.code
        self.fix_class_name(title, number, leger, program)
        report["class_name"] = leger["class_name"]
        if not self.ensure_predicates(title, capaian):
            return
        term = self.resolve_term(title, year, number, leger["report_date"], filled)
        people = self.match_students(title, filled, identities, year)
        group = self.resolve_group(title, leger, year, program, people)
        if group is None:
            return
        report["class_group"] = group.name
        try:
            locks.ensure_editable(group, term, importing_archive=True)
        except ValidationError:
            self.error(title, f"rapor {group.name} {term} sudah diajukan/final; buka kuncinya dulu.")
            return
        if services.semester_number(group, term) != number:
            self.error(
                title, f"rombel {group.name} (tingkat {group.grade}, {term}) adalah semester "
                f"{services.semester_number(group, term)}, bukan semester {number}.",
            )  # fmt: skip
            return
        self.archive = self.archive_year(term)
        self.year = term.academic_year
        curricula = self.resolve_curricula(title, number, program, leger, capaian, filled)
        if capaian is not None:
            self.import_descriptions(title, number, program, capaian, curricula)
        self.import_rows(title, group, term, curricula, filled, people)
        report["skipped_subjects"] = [s["code"] for s, c in zip(leger["subjects"], curricula) if c == "empty"]
        report["mismatches"], report["max_difference"] = self.compare_averages(group, term, filled, people)
        if term.start_year < self.latest_year():
            self.save_archive(title, group, term, leger["report_date"], report_sheet)
        report["term_id"], report["class_group_id"] = term.id, group.id

    # -- judul sheet yang masih bawaan template
    def fix_header(self, title, number, leger):
        if self.cohort is None:
            return
        start = self.cohort[0] + (number - 1) // 2
        year = f"{start}/{start + 1}"
        filled = len([r for r in leger["rows"] if r.has_scores]) > 1
        if leger["academic_year"] != year:
            if filled:
                self.warn(title, f"Tahun Ajaran di sheet '{leger['academic_year']}', dipakai {year} sesuai angkatan di "
                          "nama file.")  # fmt: skip
            leger["academic_year"] = year
        try:
            day = students.clean_date(leger["report_date"])
        except ValueError:
            return
        first, last = (date(start, 7, 1), date(start + 1, 2, 28)) if number % 2 else (
            date(start + 1, 1, 1), date(start + 1, 8, 31))  # fmt: skip
        if day and not first <= day <= last:
            leger["report_date"] = None
            if filled:
                self.warn(
                    title,
                    f"Tanggal Rapor di sheet ({day:%d-%m-%Y}) di luar semester {number} {year}; tidak dipakai.",
                )

    def fix_class_name(self, title, number, leger, program):
        if self.cohort is None or (number - 1) // 2 >= len(self.school.grades):
            return
        grade, label = self.school.grades[(number - 1) // 2], self.cohort[1]
        tokens = set(re.split(r"[\s\-]+", key(leger["class_name"])))
        words = label.split()
        parallel = words[-1] if words[-1].isdigit() and int(words[-1]) > 1 else None
        if (
            grade in tokens
            and tokens & {program.code.upper(), words[0]}
            and (not parallel or parallel in tokens)
        ):
            return
        name = f"{grade}-{label}"
        self.warn(title, f"Kelas di sheet '{leger['class_name']}', dipakai {name} sesuai nama file.")
        leger["class_name"], leger["phase"] = name, PHASES.get(grade, "")

    def archive_year(self, term):
        """Tahun ajaran arsip, atau "" untuk tahun berjalan."""
        return "" if term.start_year >= self.latest_year() else term.academic_year

    # -- program, predikat, semester, rombel
    def resolve_program(self, title, leger, capaian):
        if self.program is not None:
            return self.program
        programs = list(Program.objects.filter(school=self.school))
        if self.program_id:
            self.program = next((p for p in programs if p.id == self.program_id), None)
            if self.program is None:
                self.error(title, "program keahlian yang dipilih tidak ditemukan.")
            return self.program
        names = {key(capaian["concentration"]), key(capaian["program"])} - {""} if capaian else set()
        found = [p for p in programs if key(p.concentration) in names]
        found = found or [p for p in programs if key(p.program_name) in names]
        if not found:
            tokens = set(re.split(r"[\s\-]+", key(leger["class_name"])))
            found = [p for p in programs if p.code.upper() in tokens]
        if len(found) != 1:
            self.error(
                title, "program keahlian tidak dikenali dari file; pilih program keahlian di form impor."
            )
            return None
        self.program = found[0]
        return self.program

    def ensure_predicates(self, title, capaian):
        if self.predicates is None:
            self.predicates = list(Predicate.objects.filter(school=self.school).order_by("-min_score"))
        if not capaian:
            if not self.predicates:
                self.error(title, "predikat belum diatur (Pengaturan > Predikat).")
                return False
            return True
        if not self.predicates:
            for name, low, high in capaian["predicates"]:
                self.predicates.append(
                    Predicate.objects.create(school=self.school, name=nice_name(name), min_score=low, max_score=high)
                )  # fmt: skip
            self.predicates.sort(key=lambda p: -p.min_score)
        capaian["predicate_objects"] = []
        for name, low, high in capaian["predicates"]:
            found = next((p for p in self.predicates if key(p.name) == key(name)), None)
            found = found or next(
                (p for p in self.predicates if (p.min_score, p.max_score) == (low, high)), None
            )
            if found is None:
                self.error(title, f"predikat '{name} ({low}-{high})' tidak ada di Pengaturan > Predikat.")
                return False
            capaian["predicate_objects"].append(found)
        return True

    def resolve_term(self, title, year, number, report_date, rows):
        semester = 1 if number % 2 else 2
        term, created = AcademicTerm.objects.get_or_create(
            school=self.school, academic_year=year, semester=semester
        )
        self.counts["terms"] += int(created)
        try:
            day = students.clean_date(report_date)
        except ValueError:
            day = None
            self.warn(title, f"tanggal rapor '{students.text(report_date)}' tidak terbaca.")
        # Rapor kelas akhir semester genap dibagikan lebih awal: tanggalnya hanya untuk rombel itu (ReportArchive)
        is_final = number == len(self.school.grades) * 2
        if term.start_year < self.latest_year() and (is_final or term.report_date):
            return term
        if day and term.report_date is None:
            term.report_date = day
            term.save(update_fields=["report_date"])
        elif day and term.report_date != day:
            self.warn(title, f"tanggal rapor di file {day:%d-%m-%Y} berbeda dengan {term} ({term.report_date:%d-%m-%Y}); "
                      "tidak diubah.")  # fmt: skip
        return term

    def match_students(self, title, rows, identities, year):
        """{nomor baris: Student}; yang tidak cocok = error."""
        people, seen = {}, {}
        school_students = Student.objects.filter(school=self.school)
        for row in rows:
            student = self.find_student(row.name, identities, year, school_students)
            if isinstance(student, str):
                self.error(title, f"baris {row.number} ({row.name}): {student}")
                continue
            if student.id in seen:
                self.error(
                    title,
                    f"baris {row.number} dan {seen[student.id]}: {student.full_name} tercantum dua kali.",
                )
                continue
            seen[student.id] = row.number
            people[row.number] = student
        self.counts["students"] += len(people)
        return people

    def find_student(self, name, identities, year, queryset):
        same = identities.get(key(name), [])
        if len(same) == 1:
            nisn, nis = same[0]["nisn"], same[0]["nis"]
            in_file_nisn = sum(
                1 for items in identities.values() for i in items if nisn and i["nisn"] == nisn
            )
            if nisn and in_file_nisn == 1:
                found = list(queryset.filter(nisn=nisn)[:2])
                if len(found) == 1:
                    return found[0]
            if nis:
                found = list(queryset.filter(students.same_nis(nis), full_name__iexact=name)[:2])
                if len(found) == 1:
                    return found[0]
        found = list(queryset.filter(full_name__iexact=name))
        if len(found) == 1:
            return found[0]
        if len(found) > 1:
            in_year = [s for s in found if s.memberships.filter(class_group__academic_year=year).exists()]
            if len(in_year) == 1:
                return in_year[0]
            return f"nama ini dipakai {len(found)} siswa di buku induk; lengkapi NISN di sheet DATA PESERTA DIDIK."
        return "siswa tidak ditemukan di Buku Induk (impor Buku Induk / Ambil dari LMS dulu)."

    def resolve_group(self, title, leger, year, program, people):
        """Rombel siswa-siswa itu di tahun ajaran tersebut; tidak ada = dicari lewat nama, lalu dibuat."""
        memberships = ClassMember.objects.filter(
            student__in=people.values(), class_group__academic_year=year, class_group__school=self.school
        ).select_related("class_group")
        counts = {}
        for member in memberships:
            counts[member.class_group] = counts.get(member.class_group, 0) + 1
        group = max(counts, key=counts.get) if counts else None
        if group is None:
            name = tight(leger["class_name"])
            group = next(
                (g for g in ClassGroup.objects.filter(school=self.school, academic_year=year) if tight(g.name) == name),
                None,
            )  # fmt: skip
        if group is None:
            grade = (
                re.split(r"[\s\-]+", leger["class_name"].strip())[0].upper() if leger["class_name"] else ""
            )
            if grade not in self.school.grades:
                self.error(
                    title, f"tingkat kelas '{leger['class_name']}' tidak dikenali; buat rombelnya dulu."
                )
                return None
            group = ClassGroup.objects.create(
                school=self.school, academic_year=year, name=leger["class_name"].strip()[:50], grade=grade,
                phase=leger["phase"][:5] or PHASES.get(grade, ""), program=program,
            )  # fmt: skip
            self.counts["class_groups"] += 1
        if group.program_id != program.id:
            self.error(title, f"rombel {group.name} terdaftar di program {group.program}, bukan {program}.")
            return None
        by_student = {m.student_id: m.class_group for m in memberships}
        number = group.members.aggregate(m=Max("number"))["m"] or 0
        for student in people.values():
            current = by_student.get(student.id)
            if current is None:
                number += 1
                ClassMember.objects.create(
                    school=self.school, class_group=group, student=student, number=number
                )
                self.counts["members"] += 1
            elif current != group:
                self.warn(
                    title,
                    f"{student.full_name} tercatat di rombel {current.name}; nilainya disimpan di sana.",
                )
        return group

    def save_archive(self, title, group, term, report_date, sheet):
        try:
            day = students.clean_date(report_date)
        except ValueError:
            day = None
        name, number = read_signature(sheet) if sheet is not None else ("", "")
        if name:
            number = self.homeroom_number(title, name, number)
        archive, created = ReportArchive.objects.get_or_create(
            class_group=group, term=term,
            defaults={"school": self.school, "report_date": day, "homeroom_name": name, "homeroom_number": number,
                      "file_name": self.file_name[:200]},
        )  # fmt: skip
        if not created and (archive.homeroom_name != name or archive.report_date != day):
            self.warn(
                title,
                f"tanggal/wali kelas arsip {group.name} sudah ada dari '{archive.file_name}'; tidak diubah.",
            )
        self.link_homeroom(group, archive)

    def link_homeroom(self, group, archive):
        """Wali kelas rombel lama = akun guru aktif dengan nomor pegawai DAN nama yang sama dengan arsip. Wali kelas
        yang sudah diisi tidak diganti; tanpa akun yang cocok dibiarkan kosong (cetakan tetap memakai arsip).
        """
        if group.homeroom_teacher_id or not archive.homeroom_number:
            return
        teacher = User.objects.filter(
            schools=self.school, role=Role.TEACHER, is_active=True, nip=archive.homeroom_number
        ).first()
        if teacher and same_person(teacher.full_name, archive.homeroom_name):
            group.homeroom_teacher = teacher
            group.save(update_fields=["homeroom_teacher"])

    def homeroom_number(self, title, name, number):
        """Nomor pegawai dari akun guru LMS bernama sama; nomor di file yang ternyata milik guru lain dikosongkan."""
        if self.teachers is None:
            self.teachers = [
                (bare_name(u.full_name), u.nip or "", u.full_name)
                for u in User.objects.filter(schools=self.school).exclude(role=Role.STUDENT)
            ]
        own = {nip for who, nip, _ in self.teachers if who == bare_name(name) and nip}
        if len(own) == 1:
            return own.pop()
        owner = next((full for who, nip, full in self.teachers if number and nip == number), None)
        if owner and not same_person(owner, name):
            self.warn(
                title, f"nomor pegawai {number} untuk wali kelas {name} adalah milik {owner}; dikosongkan."
            )
            return ""
        return number

    # -- mapel
    def resolve_curricula(self, title, number, program, leger, capaian, rows):
        """Satu entri per kolom mapel leger: Curriculum, atau "empty" (kolom kosong) / None (tidak dikenali)."""
        names = [name for name, _ in capaian["items"]] if capaian else []
        if capaian and len(names) != len(leger["subjects"]):
            self.warn(title, f"jumlah mapel di CAPAIAN ({len(names)}) berbeda dengan LEGER ({len(leger['subjects'])}); "
                      "mapel dicocokkan lewat singkatan saja.")  # fmt: skip
            names = []
        existing = list(
            Curriculum.objects.filter(
                program=program, semester_number=number, academic_year=self.year
            ).select_related("subject")
        )
        subjects = list(Subject.objects.filter(school=self.school))
        order = max((c.order for c in existing), default=0)
        result = []
        for index, item in enumerate(leger["subjects"]):
            full_name = names[index] if names else ""
            if all(row.scores[index] is None for row in rows):
                result.append("empty")
                continue
            code = key(item["code"])
            wanted = subject_key(full_name)
            # Arsip dipakai beberapa rombel (DKV 1 & DKV 2) yang mapel pilihannya bisa beda: singkatan umum tidak cukup
            by_code = not (wanted and code in GENERIC_CODES and (self.archive or self.create_subjects))
            curriculum = next(
                (c for c in existing if wanted and subject_key(c.subject.name) == wanted), None
            ) or next((c for c in existing if by_code and key(c.leger_code) == code), None)
            if curriculum is None:
                subject = next((s for s in subjects if wanted and subject_key(s.name) == wanted), None) or next(
                    (s for s in subjects if by_code and key(s.code) == code), None
                )  # fmt: skip
                if subject is None and self.create_subjects and full_name:
                    subject = self.create_subject(full_name, code, program, subjects)
                if subject is None:
                    label = f"{full_name} ({item['code']})" if full_name else item["code"]
                    self.error(title, f"mapel {label} belum ada di Mata Pelajaran LMS; tambahkan dulu.")
                    result.append(None)
                    continue
                curriculum = next((c for c in existing if c.subject_id == subject.id), None)
                if curriculum is None:
                    order += 1
                    curriculum = Curriculum.objects.create(
                        school=self.school, program=program, semester_number=number, subject=subject,
                        subject_group=self.subject_group(item["group"]), leger_code=item["code"][:20], order=order,
                        academic_year=self.year,
                    )  # fmt: skip
                    existing.append(curriculum)
                    self.counts["curricula"] += 1
            result.append(curriculum)
        return result

    def create_subject(self, full_name, code, program, subjects):
        used = {key(s.code) for s in subjects}
        base = re.sub(r"[^A-Z0-9]", "", code) or "RAPOR"
        options = [base, f"{base}-{program.code.upper()}", *(f"{base}-{n}" for n in range(2, 100))]
        subject = Subject.objects.create(
            school=self.school, code=next(c for c in options if c not in used), name=full_name
        )
        subjects.append(subject)
        self.created_subjects.append({"code": subject.code, "name": subject.name})
        return subject

    def subject_group(self, label):
        name = nice_name(label) or "Belum dikelompokkan"
        found = next(
            (g for g in SubjectGroup.objects.filter(school=self.school) if key(g.name) == key(name)), None
        )
        if found:
            return found
        order = (SubjectGroup.objects.filter(school=self.school).aggregate(m=Max("order"))["m"] or 0) + 1
        return SubjectGroup.objects.create(school=self.school, name=name, order=order)

    def import_descriptions(self, title, number, program, capaian, curricula):
        """Bank deskripsi dari CAPAIAN; yang sudah ada & berbeda tidak ditimpa."""
        pairs = []
        if len(capaian["items"]) == len(curricula):
            pairs = [
                (c, texts) for c, (_, texts) in zip(curricula, capaian["items"]) if isinstance(c, Curriculum)
            ]
        if capaian["co_curricular"] and not self.archive:
            pairs.append((None, capaian["co_curricular"]))
        differs = 0
        for curriculum, texts in pairs:
            for predicate, text in zip(capaian["predicate_objects"], texts):
                if not text:
                    continue
                lookup = {"program": program, "semester_number": number, "curriculum": curriculum,
                          "predicate": predicate, "academic_year": self.year}  # fmt: skip
                found = DescriptionBank.objects.filter(**lookup).first()
                if found is None:
                    DescriptionBank.objects.create(school=self.school, text=text, **lookup)
                    self.counts["descriptions"] += 1
                elif not same_text(found.text, text):
                    differs += 1
        if differs:
            self.warn(title, f"{differs} kalimat bank deskripsi sudah ada dan berbeda; tidak ditimpa (capaian tiap "
                      "siswa tetap disimpan persis seperti leger).")  # fmt: skip

    # -- nilai & data wali kelas
    def import_rows(self, title, group, term, curricula, rows, people):
        bank = {
            (d.curriculum_id, d.predicate_id): d.text
            for d in DescriptionBank.objects.filter(program=group.program, semester_number=services.semester_number(group, term),
                                                    academic_year=term.academic_year)
        }  # fmt: skip
        extras = {key(e.name): e for e in Extracurricular.objects.filter(school=self.school)}
        kept = []
        for row in rows:
            student = people.get(row.number)
            if student is None:
                continue
            target = student.memberships.filter(class_group__academic_year=term.academic_year).first()
            target_group = target.class_group if target else group
            for index, curriculum in enumerate(curricula):
                score = row.scores[index]
                if not isinstance(curriculum, Curriculum) or score is None:
                    continue
                predicate = services.predicate_for(self.predicates, score)
                auto = bank.get((curriculum.id, predicate.id), "") if predicate else ""
                text = row.descriptions[index]
                description = text if text and not same_text(text, auto) else ""
                grade = ReportGrade.objects.filter(student=student, curriculum=curriculum, term=term).first()
                if grade is None:
                    ReportGrade.objects.create(
                        school=self.school, student=student, curriculum=curriculum, term=term, class_group=target_group,
                        score=score, source=GradeSource.IMPORT, description=description,
                        description_edited=bool(description), updated_by=self.user,
                    )  # fmt: skip
                    self.counts["grades_created"] += 1
                elif grade.source == GradeSource.IMPORT:
                    if grade.score == score and grade.description == description:
                        self.counts["grades_unchanged"] += 1
                        continue
                    grade.score, grade.description, grade.description_edited = (
                        score,
                        description,
                        bool(description),
                    )
                    grade.updated_by = self.user
                    grade.save()
                    self.counts["grades_updated"] += 1
                elif grade.score == score:
                    self.counts["grades_unchanged"] += 1
                else:
                    self.counts["grades_kept"] += 1
                    kept.append(f"{student.full_name} {curriculum.leger_code or curriculum.subject.name}: "
                                f"{grade.score} di rapor, {score} di file")  # fmt: skip
            self.import_record(title, student, term, target_group, row, bank)
            self.import_extras(student, term, row, extras)
        if kept:
            self.warn(title, f"{len(kept)} nilai sudah ada (dari LMS/manual) dan berbeda, tidak ditimpa: "
                      + "; ".join(kept[:10]) + (" ..." if len(kept) > 10 else ""))  # fmt: skip

    def import_record(self, title, student, term, group, row, bank):
        if not (
            row.co_curricular or row.note or any(v is not None for v in (row.sick, row.permit, row.absent))
        ):
            return
        record, created = SemesterRecord.objects.get_or_create(
            student=student, term=term, defaults={"school": self.school, "class_group": group}
        )
        changed = created
        if row.co_curricular:
            predicate = grades.predicate_for_average(self.predicates, row.average)
            auto = bank.get((None, predicate.id), "") if predicate and not self.archive else ""
            if not record.co_curricular_edited and not same_text(row.co_curricular, auto):
                record.co_curricular, record.co_curricular_edited = row.co_curricular, True
                changed = True
            elif record.co_curricular_edited and not same_text(record.co_curricular, row.co_curricular):
                self.warn(title, f"kokurikuler {student.full_name} sudah diisi; tidak ditimpa.")
        if all(getattr(record, f) is None for f in ("sick", "permit", "absent")):
            if any(v is not None for v in (row.sick, row.permit, row.absent)):
                record.sick, record.permit, record.absent = row.sick or 0, row.permit or 0, row.absent or 0
                record.attendance_source = AttendanceSource.MANUAL
                changed = True
        elif (record.sick, record.permit, record.absent) != (row.sick or 0, row.permit or 0, row.absent or 0):
            self.warn(title, f"ketidakhadiran {student.full_name} sudah diisi; tidak ditimpa.")
        if row.note and not record.homeroom_note:
            record.homeroom_note, changed = row.note, True
        elif row.note and not same_text(record.homeroom_note, row.note):
            self.warn(title, f"catatan wali kelas {student.full_name} sudah diisi; tidak ditimpa.")
        if changed:
            record.updated_by = self.user
            record.save()
            self.counts["records"] += 1

    def import_extras(self, student, term, row, extras):
        if not row.extras or StudentExtra.objects.filter(student=student, term=term).exists():
            return
        for order, item in enumerate(row.extras):
            extra = extras.get(key(item["name"]))
            if extra is None:
                position = (
                    Extracurricular.objects.filter(school=self.school).aggregate(m=Max("order"))["m"] or 0
                ) + 1
                extra = Extracurricular.objects.create(
                    school=self.school, name=item["name"][:100], order=position
                )
                extras[key(extra.name)] = extra
            StudentExtra.objects.get_or_create(
                student=student, term=term, extracurricular=extra,
                defaults={"school": self.school, "score": item["score"], "description": item["description"], "order": order},
            )  # fmt: skip
            self.counts["extras"] += 1

    def compare_averages(self, group, term, rows, people):
        """Rata-rata nilai tersimpan (semua mapel struktur kurikulum semester itu) vs NILAI RATA-RATA di leger."""
        curricula = grades.curricula_for(group, term)
        stored = {}
        for grade in ReportGrade.objects.filter(
            term=term, curriculum__in=curricula, student__in=people.values()
        ):
            stored.setdefault(grade.student_id, []).append(grade.score)
        mismatches, largest = [], 0.0
        for row in rows:
            student = people.get(row.number)
            if student is None or row.average is None:
                continue
            value = grades.exact_average(stored.get(student.id, []))
            difference = abs((value or 0) - row.average)
            largest = max(largest, difference)
            # Nilai yang dibulatkan membuat rata-rata bergeser kurang dari 0,5
            if difference > (0.5 if row.rounded else TOLERANCE):
                mismatches.append(
                    {"student": student.full_name, "file": round(row.average, 4),
                     "lms": round(value, 4) if value is not None else None}
                )  # fmt: skip
        return mismatches[:LIST_LIMIT], round(largest, 6)


def run_import(school, user, file, program_id=None, semesters=None, dry_run=True, confirm_update=False,
               create_subjects=False, round_scores=False):  # fmt: skip
    name = Path(getattr(file, "name", "") or "").name
    update_file = is_update_file(name)
    if not dry_run and update_file and not confirm_update:
        raise ValidationError(
            {
                "confirm_update": "File UPDATE dipakai sebagai versi resmi: centang konfirmasi sebelum menyimpan."
            }
        )
    workbook = open_workbook(file)
    importer = Importer(school, user, name, program_id=program_id, semesters=semesters, create_subjects=create_subjects,
                        round_scores=round_scores)  # fmt: skip
    try:
        with transaction.atomic():
            importer.run(workbook)
            saved = not dry_run and not importer.errors
            if saved:
                for sheet in importer.sheets:
                    if sheet["status"] == "imported" and sheet.get("term_id"):
                        AuditLog.objects.create(
                            school=school, user=user, action="history_import", table="rpt_grade",
                            class_group_id=sheet["class_group_id"], term_id=sheet["term_id"],
                            new_value={"sheet": sheet["sheet"], "counts": importer.counts}, note=name[:200],
                        )  # fmt: skip
            else:
                transaction.set_rollback(True)
    finally:
        workbook.close()
    warnings = list(importer.warnings)
    if not update_file:
        warnings.insert(
            0, "Jika ada file 'UPDATE ...' untuk jurusan & angkatan ini, impor file UPDATE itu (versi resmi)."
        )
    for sheet in importer.sheets:
        sheet.pop("term_id", None)
        sheet.pop("class_group_id", None)
    return {
        "dry_run": dry_run,
        "saved": saved,
        "file_name": name,
        "is_update_file": update_file,
        "program": {"id": importer.program.id, "code": importer.program.code} if importer.program else None,
        "counts": importer.counts,
        "created_subjects": importer.created_subjects,
        "sheets": importer.sheets,
        "errors": importer.errors[:LIST_LIMIT],
        "error_total": len(importer.errors),
        "warnings": warnings[:LIST_LIMIT],
    }
