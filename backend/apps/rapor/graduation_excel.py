"""Ekspor Leger Tabulasi Nilai (RPT-F02) dengan tata letak sheet "LEGER NILAI" lama, dan impor nomor kelulusan.

Ekspor: judul (Program Keahlian, Konsentrasi Keahlian, Kelas, Tahun Ajaran, Tanggal Kelulusan, Tanggal Cetak), lalu
NO, NAMA LENGKAP, NOMOR IJAZAH, NOMOR SURAT, per kelompok mapel per mapel kolom SMT 1..n + RATA2, RATA-RATA,
EKSTRAKURIKULER (EKSTRA 1..k), NILAI (ekskul per semester), KETIDAKHADIRAN (S, I, A per semester).

Impor (file hasil ekspor atau sheet LEGER NILAI file lama): HANYA nomor ijazah & nomor surat per siswa (dicocokkan lewat
nama anggota rombel) + Tanggal Kelulusan / Tanggal Cetak dari judul untuk siswa yang tanggalnya masih kosong. Nilai
tidak diimpor dari sini (nilai semester lewat Impor Rapor Lama). Nomor surat dipakai untuk SKL dan, bila nomor transkrip
masih kosong, juga untuk transkrip (file lama memakai satu nomor untuk keduanya). Semua atau tidak sama sekali.
"""

import io

from django.db import transaction
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from rest_framework.exceptions import ValidationError

from apps.common.excel import open_workbook

from . import graduation, history_import, students
from .history_import import key
from .leger import long_date

SHEET = "LEGER NILAI"
MAX_ROWS = 400
FONT = "Arial"
HEAD_FILL = PatternFill("solid", fgColor="FFD8D8D8")
SOFT_FILL = PatternFill("solid", fgColor="FFF2F2F2")
THIN = Side(style="thin")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
TOP_ROW, SUB_ROW, LEAF_ROW, NUMBER_ROW, FIRST_ROW = 9, 10, 11, 12, 13


INTERNAL_TITLE = "LEGER TABULASI NILAI MURNI - DOKUMEN INTERNAL, BUKAN RAPOR RESMI"


def columns_of(data):
    """[(judul baris 9, judul baris 10 atau None, judul baris 11 atau None, lebar, isi)]. None = sel digabung ke atas."""
    n = data["semesters"]
    columns = [("NO", None, None, 6, ("number",)), ("NAMA LENGKAP", None, None, 38, ("name",)),
               ("NOMOR IJAZAH", None, None, 24, ("certificate_number",)),
               ("NOMOR SURAT", None, None, 27, ("letter_number",))]  # fmt: skip
    for subject in data["subjects"]:
        top = subject["group_name"].upper()
        for number in range(1, n + 1):
            columns.append((top, subject["name"], f"SMT {number}", 8.6, ("score", subject["id"], number)))
        columns.append((top, subject["name"], "RATA2", 9, ("final", subject["id"])))
    columns.append(("RATA-RATA", None, None, 14, ("average",)))
    extra_count = max([1] + [len(extra_names(row)) for row in data["students"]])
    for index in range(extra_count):
        columns.append(("EKSTRAKURIKULER", "", f"EKSTRA {index + 1}", 14, ("extra_name", index)))
    for number in range(1, n + 1):
        columns.append(("NILAI", "", f"SMT. {number}", 9, ("extra_score", number)))
    for number in range(1, n + 1):
        for index, letter in enumerate("SIA"):
            columns.append(("KETIDAKHADIRAN", f"SMT. {number}", letter, 5, ("absence", number, index)))
    return columns


def extra_names(row):
    names = []
    for number in sorted(row["extras"], key=int):
        for item in row["extras"][number]:
            if item["name"] not in names:
                names.append(item["name"])
    return names


def cell_value(row, kind):
    name = kind[0]
    if name == "number":
        return row["number"]
    if name == "name":
        return row["full_name"]
    if name in ("certificate_number", "letter_number"):
        return row[name] or None
    subjects = {item["subject_id"]: item for item in row["transcript"]["subjects"]}
    if name == "score":
        return subjects[kind[1]]["semesters"][str(kind[2])]
    if name == "final":
        return subjects[kind[1]]["final"]
    if name == "average":
        return row["transcript"]["average"]
    if name == "extra_name":
        names = extra_names(row)
        return names[kind[1]] if kind[1] < len(names) else None
    if name == "extra_score":
        scores = [i["score"] for i in row["extras"].get(str(kind[1]), []) if i["score"] is not None]
        return (scores[0] if len(scores) == 1 else "\n".join(map(str, scores))) if scores else None
    if name == "absence":
        values = row["absences"].get(str(kind[1]))
        return (values[kind[2]] or 0) if values else None
    return None


def runs(columns, width):
    """[(kolom awal, kolom akhir, contoh kolom)] untuk kolom berurutan yang `width` judul pertamanya sama."""
    result, start = [], 1
    for index in range(1, len(columns) + 1):
        if index == len(columns) or columns[index][:width] != columns[index - 1][:width]:
            result.append((start, index, columns[index - 1]))
            start = index + 1
    return result


def merge_headers(sheet, columns):
    """Judul berurutan yang sama digabung; kolom tanpa sub-judul digabung ke bawah (seperti leger lama)."""

    def merge(top, left, bottom, right):
        if (top, left) != (bottom, right):
            sheet.merge_cells(start_row=top, start_column=left, end_row=bottom, end_column=right)

    for left, right, (_, sub, *_) in runs(columns, 1):
        if sub is None:  # NO, NAMA, NOMOR, RATA-RATA: satu kolom setinggi tiga baris
            for column in range(left, right + 1):
                merge(TOP_ROW, column, LEAF_ROW, column)
        else:  # sub-judul kosong = judul atas menempati baris 9-10
            merge(TOP_ROW, left, SUB_ROW if sub == "" else TOP_ROW, right)
    for left, right, (_, sub, *_) in runs(columns, 2):
        if sub:
            merge(SUB_ROW, left, SUB_ROW, right)


def export(class_group, version="resmi"):
    """Leger Tabulasi .xlsx. Bawaan nilai resmi (untuk dinas); "murni" diberi judul dokumen internal (RPT-I04)."""
    data = graduation.tabulation(class_group, version)
    program = class_group.program
    workbook = Workbook()
    ws = workbook.active
    ws.title = SHEET
    ws["A1"] = "LEGER TABULASI NILAI" if version == "resmi" else INTERNAL_TITLE
    ws["A1"].font = Font(name=FONT, size=14, bold=True)
    info = [
        ("Program Keahlian", program.program_name),
        ("Konsentrasi Keahlian", program.concentration),
        ("Kelas", class_group.name),
        ("Tahun Ajaran", class_group.academic_year),
        (
            "Tanggal Kelulusan",
            long_date(graduation.most_common([r["graduation_date"] for r in data["students"]])),
        ),
        ("Tanggal Cetak", long_date(graduation.most_common([r["issued_on"] for r in data["students"]]))),
    ]
    for offset, (label, value) in enumerate(info, start=2):
        ws.merge_cells(start_row=offset, start_column=1, end_row=offset, end_column=2)
        ws.merge_cells(start_row=offset, start_column=3, end_row=offset, end_column=7)
        ws.cell(offset, 1, label).font = Font(name=FONT, size=12)
        ws.cell(offset, 1).fill = SOFT_FILL
        ws.cell(offset, 3, value).font = Font(name=FONT, size=12, bold=True)

    columns = columns_of(data)
    head_font = Font(name=FONT, size=11, bold=True)
    for index, (top, sub, leaf, width, _) in enumerate(columns, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width
        for row, value in ((TOP_ROW, top), (SUB_ROW, sub or None), (LEAF_ROW, leaf)):
            cell = ws.cell(row, index, value)
            cell.font, cell.fill, cell.alignment, cell.border = head_font, HEAD_FILL, CENTER, BOX
        number = ws.cell(NUMBER_ROW, index, index)
        number.font, number.fill, number.alignment, number.border = (
            Font(name=FONT, size=9),
            HEAD_FILL,
            CENTER,
            BOX,
        )
    merge_headers(ws, columns)
    ws.row_dimensions[SUB_ROW].height = 45

    body = Font(name=FONT, size=11)
    for offset, row in enumerate(data["students"]):
        for index, (_, _, _, _, kind) in enumerate(columns, start=1):
            cell = ws.cell(FIRST_ROW + offset, index, cell_value(row, kind))
            cell.font, cell.border = body, BOX
            cell.alignment = LEFT if kind[0] in ("name", "certificate_number", "letter_number") else CENTER
            if kind[0] in ("final", "average"):
                cell.number_format = "0.00"
                cell.fill = SOFT_FILL
    ws.freeze_panes = ws.cell(FIRST_ROW, 3)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


# --- Impor nomor kelulusan ---


def is_number_row(raw):
    """Baris nomor kolom di bawah judul (1, 2, 3, ... sampai ratusan kolom, jadi tidak memakai batas < 60)."""
    return [students.text(v) for v in raw[:4]] == ["1", "2", "3", "4"]


def read_sheet(sheet):
    rows = [list(r) for r in sheet.iter_rows(values_only=True, max_row=MAX_ROWS)]
    dates = {}
    for raw in rows[:8]:
        label = key(raw[0]) if raw else ""
        value = next((v for v in raw[1:] if v not in (None, "")), None) if raw else None
        if "KELULUSAN" in label:
            dates["graduation_date"] = value
        elif "CETAK" in label:
            dates["issued_on"] = value
    head = history_import.find_table(rows, "NAMA")
    if head is None:
        raise ValueError("Judul tabel (NO, NAMA LENGKAP) tidak ditemukan.")
    top = [key(v) for v in rows[head]]

    def find(*words):
        return next((i for i, label in enumerate(top) if label and all(w in label for w in words)), None)

    certificate, letter = find("IJAZAH"), find("SURAT")
    if certificate is None and letter is None:
        raise ValueError("Kolom NOMOR IJAZAH / NOMOR SURAT tidak ditemukan.")
    data = []
    for number, raw in enumerate(rows[head + 1 :], start=head + 2):
        if len(raw) < 4 or is_number_row(raw):
            continue
        name = students.text(raw[1])
        if not name or name.startswith("="):
            continue

        def value(index):
            return students.text(raw[index]) if index is not None and index < len(raw) else ""

        data.append({"row": number, "name": name, "certificate_number": value(certificate),
                     "letter_number": value(letter)})  # fmt: skip
    return dates, data


def run_import(class_group, file, user, dry_run=True):
    if not graduation.is_final_grade(class_group):
        raise ValidationError({"detail": "Data kelulusan hanya untuk rombel tingkat akhir."})
    workbook = open_workbook(file)
    sheets = {s.title.strip().upper(): s for s in workbook.worksheets}
    sheet = sheets.get(SHEET) or workbook.worksheets[0]
    try:
        dates, rows = read_sheet(sheet)
    except ValueError as error:
        raise ValidationError({"file": str(error)})
    finally:
        workbook.close()
    filled = [r for r in rows if r["certificate_number"] or r["letter_number"]]
    if not filled:
        raise ValidationError({"file": "Belum ada nomor ijazah / nomor surat di file."})
    if len(filled) == 1 and len(rows) > 1:
        raise ValidationError(
            {"file": "Baru satu siswa yang terisi (baris contoh template). Isi dulu nomornya."}
        )
    errors = []
    parsed = {}
    for field, value in dates.items():
        if value in (None, ""):
            continue
        try:
            parsed[field] = students.clean_date(value)
        except ValueError as error:
            errors.append(f"{graduation.DATE_FIELDS[field]} di judul: {error}")
    members = {
        key(m.student.full_name): m.student_id
        for m in graduation.grades.members_of(class_group, whole_year=True)
    }
    _, found = graduation.members_with_graduation(class_group)
    records, result_rows = [], []
    for row in filled:
        student_id = members.get(key(row["name"]))
        if student_id is None:
            errors.append(f"Baris {row['row']}: {row['name']} bukan anggota rombel {class_group.name}.")
            continue
        current = found.get(student_id)
        record = {"student": student_id}
        if row["certificate_number"]:
            record["certificate_number"] = row["certificate_number"]
        if row["letter_number"]:
            record["letter_number"] = row["letter_number"]
            if not (current and current.transcript_number):
                record["transcript_number"] = row["letter_number"]
        for field, day in parsed.items():
            if not (current and getattr(current, field)):
                record[field] = day.isoformat()
        records.append(record)
        result_rows.append({"row": row["row"], "full_name": row["name"],
                            "certificate_number": row["certificate_number"],
                            "letter_number": row["letter_number"]})  # fmt: skip
    result = {"dry_run": dry_run, "saved": False, "rows": result_rows, "changed": 0,
              "dates": {k: long_date(v) for k, v in parsed.items()}}  # fmt: skip
    with transaction.atomic():
        if not errors:
            try:
                result["changed"] = graduation.save_records(class_group, records, user, full=True)
            except ValidationError as error:
                errors.extend(str(m) for m in error.detail.get("records", [error.detail]))
        result["saved"] = not dry_run and not errors
        if not result["saved"]:
            transaction.set_rollback(True)
    result["errors"] = errors
    return result
