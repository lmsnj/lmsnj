"""Leger semester per rombel (RPT-F01): data layar + ekspor xlsx dengan tata letak sheet "LEGER SMT n" lama.

Kolom: NO, NAMA LENGKAP, lalu per kelompok mapel (urutan Struktur Kurikulum) dua kolom per mapel (nilai +
capaian kompetensi), NILAI RATA-RATA, KOKURIKULER, EKSTRAKURIKULER (ekstra, nilai, keterangan),
KETIDAKHADIRAN (S, I, A), CATATAN WALI KELAS. Ekstrakurikuler, ketidakhadiran, dan catatan wali kelas
diisi wali kelas di Tahap 2 (RPT-D02..D04); sampai saat itu kolomnya kosong.
"""

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import grades, homeroom, services
from .grades import exact_average, predicate_for_average  # noqa: F401 (dipakai test & modul lain)

MONTHS = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober",
          "November", "Desember"]  # fmt: skip


def long_date(value):
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}" if value else ""


# Isian sel yang ikut dikirim untuk tampilan berdampingan (RPT-I03)
BOTH_KEYS = ("pure_score", "official_score", "official_source", "official_reason", "official_stale")


def build(class_group, term, version="murni"):
    """Leger satu rombel. `version` = "murni" / "resmi" menentukan nilai, predikat, deskripsi, dan rata-rata
    utama; setiap sel juga membawa kedua nilai (`pure_score`, `official_score`) dan baris membawa kedua rata-rata
    agar layar bisa menampilkan Murni / Resmi / Berdampingan tanpa memuat ulang."""
    curricula = grades.curricula_for(class_group, term)
    students, predicates = grades.sheet(class_group, term, curricula, version)
    groups = []
    for curriculum in curricula:
        if not groups or groups[-1]["id"] != curriculum.subject_group_id:
            groups.append(
                {"id": curriculum.subject_group_id, "name": curriculum.subject_group.name, "curricula": []}
            )
        groups[-1]["curricula"].append(
            {"id": curriculum.id, "code": curriculum.leger_code or curriculum.subject.code,
             "subject_name": curriculum.subject.name}
        )  # fmt: skip
    records = {r["id"]: r for r in homeroom.sheet(class_group, term)}
    rows = []
    for student in students:
        value = exact_average([c["score"] for c in student["cells"].values()])
        predicate = predicate_for_average(predicates, value)
        record = records[student["id"]]
        rows.append(
            {
                "id": student["id"],
                "number": student["number"],
                "full_name": student["full_name"],
                "nis": student["nis"],
                "nisn": student["nisn"],
                "cells": {key: {"score": c["score"], "predicate": c["predicate"], "description": c["description"],
                                **{k: c[k] for k in BOTH_KEYS}}
                          for key, c in student["cells"].items()},  # fmt: skip
                "average": value,
                "pure_average": exact_average([c["pure_score"] for c in student["cells"].values()]),
                "official_average": exact_average([c["official_score"] for c in student["cells"].values()]),
                # kokurikuler: teks wali kelas jika diedit, selain itu otomatis dari predikat rata-rata
                "co_curricular": record["co_curricular"],
                "co_curricular_predicate": predicate.name if predicate else "",
                "extras": record["extras"],
                "sick": record["sick"],
                "permit": record["permit"],
                "absent": record["absent"],
                "homeroom_note": record["homeroom_note"],
            }
        )
    return {
        "version": version,
        "class_group": {"id": class_group.id, "name": class_group.name, "phase": class_group.phase},
        "term": {"id": term.id, "academic_year": term.academic_year, "semester": term.semester,
                 "report_date": services.report_date_of(class_group, term)},  # fmt: skip
        "semester_number": services.semester_number(class_group, term),
        "groups": groups,
        "students": rows,
    }


# Gaya mengikuti leger lama: Arial 12, judul kolom abu-abu, kolom identitas & capaian abu-abu muda.
FONT = "Arial"
HEAD_FILL = PatternFill("solid", fgColor="FFD8D8D8")
SOFT_FILL = PatternFill("solid", fgColor="FFF2F2F2")
THIN = Side(style="thin")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center")
HEADER_ROW, SUB_ROW, NUMBER_ROW, FIRST_ROW = 8, 9, 10, 11


def columns_of(data):
    """Daftar kolom: (judul atas, sub-judul atau None, lebar, jenis)."""
    columns = [("NO", None, 9.6, "number"), ("NAMA LENGKAP", None, 38.1, "name")]
    for group in data["groups"]:
        for item in group["curricula"]:
            columns.append((group["name"].upper(), item["code"], 8.6, ("score", str(item["id"]))))
            columns.append(
                (group["name"].upper(), "CAPAIAN KOMPETENSI", 42.7, ("description", str(item["id"])))
            )
    columns += [
        ("NILAI RATA-RATA", None, 15.6, "average"),
        ("KOKURIKULER", None, 46.4, "co_curricular"),
        ("EKSTRAKURIKULER", "EKSTRA", 14.7, "extra_name"),
        ("EKSTRAKURIKULER", "NILAI", 11.9, "extra_score"),
        ("EKSTRAKURIKULER", "KETERANGAN", 39.7, "extra_description"),
        ("KETIDAKHADIRAN", "S", 8.3, "sick"),
        ("KETIDAKHADIRAN", "I", 13.0, "permit"),
        ("KETIDAKHADIRAN", "A", 13.0, "absent"),
        ("CATATAN WALI KELAS", None, 50.9, "homeroom_note"),
    ]
    return columns


INTERNAL_TITLE = "LEGER NILAI MURNI - DOKUMEN INTERNAL, BUKAN RAPOR RESMI"
EXTRA_KEYS = {"extra_name": "name", "extra_score": "score", "extra_description": "description"}


def cell_value(row, kind):
    if kind in EXTRA_KEYS:
        # lebih dari satu ekskul = satu baris per ekskul di sel yang sama
        values = [e[EXTRA_KEYS[kind]] for e in row["extras"] if e[EXTRA_KEYS[kind]] not in (None, "")]
        if not values:
            return None
        return values[0] if len(values) == 1 else "\n".join(str(v) for v in values)
    if kind in ("sick", "permit", "absent"):
        return row[kind] or 0  # leger lama menulis 0 bila tidak pernah absen
    if kind == "homeroom_note":
        return row["homeroom_note"] or None
    if kind == "number":
        return row["number"]
    if kind == "name":
        return row["full_name"]
    if kind == "average":
        return row["average"]
    if kind == "co_curricular":
        return row["co_curricular"] or None
    if isinstance(kind, tuple):
        cell = row["cells"][kind[1]]
        return cell["score"] if kind[0] == "score" else (cell["description"] or None)
    return None


def export(data):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = f"LEGER SMT {data['semester_number']}"
    # Ekspor e-Rapor/Dapodik = nilai resmi; versi murni diberi tanda internal agar tidak tertukar (RPT-I04)
    sheet["A1"] = "LEGER RAPOR" if data.get("version", "resmi") == "resmi" else INTERNAL_TITLE
    sheet["A1"].font = Font(name=FONT, size=14, bold=True)
    info = [
        ("Kelas", data["class_group"]["name"]),
        ("Fase", data["class_group"]["phase"]),
        ("Semester", data["semester_number"]),
        ("Tahun Ajaran", data["term"]["academic_year"]),
        ("Tanggal Rapor", long_date(data["term"]["report_date"])),
    ]
    for offset, (label, value) in enumerate(info, start=2):
        sheet.merge_cells(start_row=offset, start_column=1, end_row=offset, end_column=2)
        sheet.merge_cells(start_row=offset, start_column=3, end_row=offset, end_column=4)
        sheet.cell(offset, 1, label).font = Font(name=FONT, size=12)
        sheet.cell(offset, 1).fill = SOFT_FILL
        sheet.cell(offset, 3, value).font = Font(name=FONT, size=12, bold=True)
        sheet.cell(offset, 3).alignment = LEFT

    columns = columns_of(data)
    head_font = Font(name=FONT, size=12, bold=True)
    for index, (title, sub, width, _) in enumerate(columns, start=1):
        letter = get_column_letter(index)
        sheet.column_dimensions[letter].width = width
        for row, value in ((HEADER_ROW, title), (SUB_ROW, sub)):
            cell = sheet.cell(row, index, value if row == HEADER_ROW or sub else None)
            cell.font, cell.fill, cell.alignment, cell.border = head_font, HEAD_FILL, CENTER, BOX
        number = sheet.cell(NUMBER_ROW, index, index)
        number.font, number.fill, number.alignment, number.border = (
            Font(name=FONT, size=9),
            HEAD_FILL,
            CENTER,
            BOX,
        )
    # Gabungkan judul: kolom tanpa sub-judul = dua baris; judul atas yang sama berurutan = satu sel lebar.
    start = 1
    for index in range(1, len(columns) + 1):
        title, sub = columns[index - 1][:2]
        if sub is None:
            sheet.merge_cells(start_row=HEADER_ROW, start_column=index, end_row=SUB_ROW, end_column=index)
            start = index + 1
            continue
        last = index == len(columns) or columns[index][0] != title or columns[index][1] is None
        if last:
            if index > start:
                sheet.merge_cells(
                    start_row=HEADER_ROW, start_column=start, end_row=HEADER_ROW, end_column=index
                )
            start = index + 1
    sheet.row_dimensions[HEADER_ROW].height = sheet.row_dimensions[SUB_ROW].height = 30.75
    sheet.row_dimensions[NUMBER_ROW].height = 11.25

    body_font = Font(name=FONT, size=12)
    for offset, row in enumerate(data["students"]):
        excel_row = FIRST_ROW + offset
        sheet.row_dimensions[excel_row].height = 24
        for index, (_, _, _, kind) in enumerate(columns, start=1):
            cell = sheet.cell(excel_row, index, cell_value(row, kind))
            cell.font, cell.border = body_font, BOX
            if kind in ("number", "average"):
                cell.alignment, cell.fill = CENTER, SOFT_FILL
            elif kind == "name":
                cell.alignment, cell.fill = LEFT, SOFT_FILL
            elif isinstance(kind, tuple) and kind[0] == "score":
                cell.alignment = CENTER
            elif isinstance(kind, tuple) or kind == "co_curricular":
                cell.alignment, cell.fill = LEFT, SOFT_FILL
            elif kind in ("sick", "permit", "absent", "extra_score"):
                cell.alignment = CENTER
            else:
                cell.alignment = LEFT
            if kind == "average":
                cell.number_format = "0"  # leger lama menampilkan rata-rata tanpa desimal
    sheet.freeze_panes = sheet.cell(FIRST_ROW, 3)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
