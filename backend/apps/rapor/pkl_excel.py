"""Ekspor & impor Leger PKL dengan tata letak sheet "LEGER PKL" lama (RPT-E01..E03).

Ekspor: judul (Kelas, Tahun Ajaran, Program, Konsentrasi, Tanggal Rapor), lalu NO, NAMA LENGKAP, TEMPAT PKL,
TANGGAL MULAI/SELESAI PKL, NAMA INSTRUKTUR (DUDI), GURU PEMBIMBING, TUJUAN PEMBELAJARAN (TPn + CAPAIAN KOMPETENSI),
NILAI RATA-RATA, KETIDAKHADIRAN (S, I, A), CATATAN.

Impor (ke rombel-semester yang dipilih): file hasil ekspor atau file rapor lama (sheet LEGER PKL; sheet CAPAIAN PKL
dipakai untuk membuat TP bila program belum punya TP). Kolom dikenali dari judulnya; siswa dicocokkan lewat nama
anggota rombel; TP dicocokkan lewat urutan. Semua atau tidak sama sekali; mode periksa membatalkan transaksi.
"""

import io

from django.db import transaction
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side
from openpyxl.utils import get_column_letter
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Role, User
from apps.common.excel import open_workbook

from . import grades, history_import, pkl, services, student_import, students
from .history_import import key, parse_days, parse_score
from .leger import long_date

LEGER_SHEET = "LEGER PKL"
CAPAIAN_SHEET = "CAPAIAN PKL"
MAX_ROWS = 400
THIN = Side(style="thin")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def export(class_group, term):
    objectives, _, rows = pkl.sheet(class_group, term)
    program = class_group.program
    workbook = Workbook()
    ws = workbook.active
    ws.title = LEGER_SHEET
    ws["A1"] = "LEGER PRAKTIK KERJA LAPANGAN"
    ws["A1"].font = Font(bold=True, size=12)
    info = [("Kelas", class_group.name), ("Tahun Ajaran", term.academic_year),
            ("Program Keahlian", program.program_name), ("Konsentrasi Keahlian", program.concentration),
            ("Tanggal Rapor", long_date(services.report_date_of(class_group, term)))]  # fmt: skip
    for row, (label, value) in enumerate(info, start=2):
        ws.cell(row, 1, label)
        ws.cell(row, 3, value)
    fixed = ["NO", "NAMA LENGKAP", "TEMPAT PKL", "TANGGAL MULAI PKL", "TANGGAL SELESAI PKL",
             "NAMA INSTRUKTUR (DUDI)", "GURU PEMBIMBING"]  # fmt: skip
    for col, label in enumerate(fixed, start=1):
        ws.cell(8, col, label)
        ws.merge_cells(start_row=8, start_column=col, end_row=9, end_column=col)
    tp_start = len(fixed) + 1
    for index, _ in enumerate(objectives):
        ws.cell(9, tp_start + index * 2, f"TP{index + 1}")
        ws.cell(9, tp_start + index * 2 + 1, "CAPAIAN KOMPETENSI")
    average_col = tp_start + len(objectives) * 2
    if objectives:
        ws.cell(8, tp_start, "TUJUAN PEMBELAJARAN")
        ws.merge_cells(start_row=8, start_column=tp_start, end_row=8, end_column=average_col - 1)
    ws.cell(8, average_col, "NILAI RATA-RATA")
    ws.merge_cells(start_row=8, start_column=average_col, end_row=9, end_column=average_col)
    ws.cell(8, average_col + 1, "KETIDAKHADIRAN")
    ws.merge_cells(start_row=8, start_column=average_col + 1, end_row=8, end_column=average_col + 3)
    for offset, label in enumerate(["S", "I", "A"], start=1):
        ws.cell(9, average_col + offset, label)
    note_col = average_col + 4
    ws.cell(8, note_col, "CATATAN")
    ws.merge_cells(start_row=8, start_column=note_col, end_row=9, end_column=note_col)
    for col in range(1, note_col + 1):
        ws.cell(10, col, col)
        for row in (8, 9, 10):
            cell = ws.cell(row, col)
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = BORDER
    for offset, row in enumerate(rows):
        r = 11 + offset
        values = [row["number"], row["full_name"], row["place"] or None, long_date(row["starts_on"]) or None,
                  long_date(row["ends_on"]) or None, row["instructor"] or None, row["mentor_name"] or None]  # fmt: skip
        for objective in objectives:
            cell = row["cells"][str(objective.id)]
            values += [cell["score"], cell["description"] or None]
        values += [
            row["exact_average"],
            row["sick"] or 0,
            row["permit"] or 0,
            row["absent"] or 0,
            row["note"] or None,
        ]
        for col, value in enumerate(values, start=1):
            cell = ws.cell(r, col, value)
            cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=col > 2)
        ws.cell(r, average_col).number_format = "0.00"
    widths = [6, 34, 22, 16, 16, 22, 22, *([8, 40] * len(objectives)), 10, 6, 6, 6, 40]
    for col, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col)].width = width
    if objectives:
        capaian = workbook.create_sheet(CAPAIAN_SHEET)
        predicates = pkl.predicates_of(class_group.school)
        texts = pkl.description_lookup(objectives)
        capaian.append(["DESKRIPSI CAPAIAN KOMPETENSI - PKL"])
        capaian.append(["Kelas", None, class_group.name])
        capaian.append(["Program Keahlian", None, program.program_name])
        capaian.append(["Konsentrasi Keahlian", None, program.concentration])
        capaian.append([])
        capaian.append(["NO", "TUJUAN PEMBELAJARAN", "DESKRIPSI"])
        capaian.append([None, None, *[f"{p.name.upper()} ({p.min_score}-{p.max_score})" for p in predicates]])
        capaian.append(list(range(1, 3 + len(predicates))))
        for number, objective in enumerate(objectives, start=1):
            capaian.append(
                [number, objective.statement, *[texts.get((objective.id, p.id), "") for p in predicates]]
            )
        for letter, width in zip("ABCDE", (6, 50, 50, 50, 50)):
            capaian.column_dimensions[letter].width = width
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def read_leger(sheet):
    rows = [list(r) for r in sheet.iter_rows(values_only=True, max_row=MAX_ROWS)]
    head = history_import.find_table(rows, "NAMA")
    if head is None or head + 1 >= len(rows):
        raise ValueError("Judul tabel (NO, NAMA LENGKAP) tidak ditemukan.")
    top = [key(v) for v in rows[head]]
    width = max(len(top), max(len(r) for r in rows[head : head + 2]))
    top += [""] * (width - len(top))

    def find(*words):
        return next((i for i, label in enumerate(top) if label and all(w in label for w in words)), None)

    columns = {"place": find("TEMPAT"), "starts_on": find("MULAI"), "ends_on": find("SELESAI"),
               "instructor": find("INSTRUKTUR"), "mentor": find("PEMBIMBING"), "tp": find("TUJUAN"),
               "average": find("RATA"), "absence": find("KETIDAKHADIRAN"), "note": find("CATATAN")}  # fmt: skip
    if columns["tp"] is None or columns["average"] is None:
        raise ValueError("Kolom TUJUAN PEMBELAJARAN / NILAI RATA-RATA tidak ditemukan.")
    tp_count = (columns["average"] - columns["tp"]) // 2
    data = []
    for number, raw in enumerate(rows[head + 2 :], start=head + 3):
        raw = raw + [None] * (width - len(raw))
        if student_import.is_number_row(raw):
            continue
        name = students.text(raw[1])
        if not name:
            continue

        def value(field):
            index = columns[field]
            return raw[index] if index is not None else None

        scores, descriptions, errors = [], [], []
        for i in range(tp_count):
            score, error = parse_score(raw[columns["tp"] + i * 2])
            if error:
                errors.append(f"TP{i + 1}: {error}")
            scores.append(score)
            descriptions.append(str(raw[columns["tp"] + i * 2 + 1] or "").strip())
        absence = columns["absence"]
        data.append(
            {"row": number, "name": name, "place": students.text(value("place")),
             "starts_on": value("starts_on"), "ends_on": value("ends_on"),
             "instructor": students.text(value("instructor")), "mentor": students.text(value("mentor")),
             "scores": scores, "descriptions": descriptions,
             "sick": parse_days(raw[absence]) if absence is not None else None,
             "permit": parse_days(raw[absence + 1]) if absence is not None else None,
             "absent": parse_days(raw[absence + 2]) if absence is not None else None,
             "note": str(value("note") or "").strip(), "errors": errors}
        )  # fmt: skip
    return tp_count, data


def read_capaian(sheet):
    """[(rumusan, [teks per predikat])] + [(nama, min, max)] predikat dari judul."""
    rows = [list(r) for r in sheet.iter_rows(values_only=True, max_row=100)]
    head = next((i for i, r in enumerate(rows[:20]) if r and key(r[0]) == "NO"), None)
    if head is None or head + 1 >= len(rows):
        raise ValueError("Judul tabel CAPAIAN PKL tidak ditemukan.")
    labels = []
    for index, label in enumerate(rows[head + 1]):
        match = history_import.PREDICATE_LABEL.match(students.text(label))
        if index >= 2 and match:
            labels.append((index, match.group(1).strip(), int(match.group(2)), int(match.group(3))))
    items = []
    for raw in rows[head + 2 :]:
        if student_import.is_number_row(raw):
            continue
        statement = students.text(raw[1]) if len(raw) > 1 else ""
        if statement:
            items.append((statement, [str(raw[i] or "").strip() if i < len(raw) else "" for i, *_ in labels]))
    return items, [(name, low, high) for _, name, low, high in labels]


def is_filled(row):
    return any(s is not None for s in row["scores"]) or bool(row["place"])


def run_import(class_group, term, file, user, dry_run=True):
    workbook = open_workbook(file)
    sheets = {s.title.strip().upper(): s for s in workbook.worksheets}
    sheet = sheets.get(LEGER_SHEET) or workbook.worksheets[0]
    errors, warnings = [], []
    try:
        tp_count, rows = read_leger(sheet)
        capaian = read_capaian(sheets[CAPAIAN_SHEET]) if CAPAIAN_SHEET in sheets else None
    except ValueError as error:
        workbook.close()
        raise ValidationError({"file": str(error)})
    workbook.close()
    filled = [r for r in rows if is_filled(r)]
    if not filled:
        raise ValidationError({"file": "Belum ada data PKL di file."})
    if len(filled) == 1 and len(rows) > 1:
        raise ValidationError(
            {"file": "Baru satu siswa yang terisi (baris contoh template). Isi dulu datanya."}
        )
    result = {"dry_run": dry_run, "saved": False, "objectives_created": 0, "rows": []}
    with transaction.atomic():
        objectives = pkl.objectives_for(class_group.program)
        predicates = pkl.predicates_of(class_group.school)
        if not objectives and capaian:
            by_name = {key(p.name): p for p in predicates}
            for order, (statement, texts) in enumerate(capaian[0], start=1):
                descriptions = {}
                for (name, low, high), text in zip(capaian[1], texts):
                    predicate = by_name.get(key(name)) or next(
                        (p for p in predicates if (p.min_score, p.max_score) == (low, high)), None
                    )
                    if predicate is None:
                        errors.append(f"Predikat '{name}' di CAPAIAN PKL tidak ada di Pengaturan > Predikat.")
                    elif text:
                        descriptions[str(predicate.id)] = text
                pkl.save_objective(class_group.school, class_group.program,
                                   {"statement": statement, "order": order, "descriptions": descriptions})  # fmt: skip
                result["objectives_created"] += 1
            objectives = pkl.objectives_for(class_group.program)
        elif capaian and [o.statement.strip() for o in objectives] != [s for s, _ in capaian[0]]:
            warnings.append("TP di CAPAIAN PKL berbeda dengan TP di pengaturan; TP pengaturan tidak diubah.")
        if len(objectives) < tp_count and any(r["scores"][len(objectives):] != [None] * (tp_count - len(objectives))
                                               for r in filled):  # fmt: skip
            errors.append(f"File berisi {tp_count} TP, pengaturan program {class_group.program.code} baru punya "
                          f"{len(objectives)} TP (Pengaturan > TP PKL).")  # fmt: skip
        texts = pkl.description_lookup(objectives)
        members = {key(m.student.full_name): m.student_id for m in grades.members_of(class_group, term)}
        teachers = {
            key(u.full_name): u.id for u in User.objects.filter(role=Role.TEACHER, schools=class_group.school)
        }
        records = []
        for row in filled:
            for text in row["errors"]:
                errors.append(f"Baris {row['row']} ({row['name']}): {text}")
            student_id = members.get(key(row["name"]))
            if student_id is None:
                errors.append(f"Baris {row['row']}: {row['name']} bukan anggota rombel {class_group.name}.")
                continue
            scores, descriptions = {}, {}
            for objective, score, text in zip(objectives, row["scores"], row["descriptions"]):
                scores[str(objective.id)] = score
                predicate = services.predicate_for(predicates, score)
                auto = texts.get((objective.id, predicate.id), "") if predicate else ""
                descriptions[str(objective.id)] = (
                    text if text and not history_import.same_text(text, auto) else ""
                )
            mentor = teachers.get(key(row["mentor"]))
            records.append(
                {"student": student_id, "place": row["place"], "starts_on": row["starts_on"],
                 "ends_on": row["ends_on"], "instructor": row["instructor"], "mentor": mentor,
                 "mentor_name": "" if mentor else row["mentor"], "sick": row["sick"], "permit": row["permit"],
                 "absent": row["absent"], "note": row["note"], "scores": scores, "descriptions": descriptions}
            )  # fmt: skip
            result["rows"].append({"row": row["row"], "full_name": row["name"], "place": row["place"],
                                   "average": grades.average(row["scores"])})  # fmt: skip
        if not errors:
            try:
                pkl.save_records(class_group, term, records, user)
            except ValidationError as error:
                detail = error.detail if isinstance(error.detail, dict) else {"detail": error.detail}
                for messages in detail.values():
                    errors.extend(str(m) for m in (messages if isinstance(messages, list) else [messages]))
        result["saved"] = not dry_run and not errors
        if not result["saved"]:
            transaction.set_rollback(True)
    result["errors"], result["warnings"] = errors, warnings
    return result
