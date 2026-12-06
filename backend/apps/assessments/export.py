"""Rekap & unduhan nilai satu lembar asesmen (Excel dan CSV).

Data rekap dibangun SATU kali di `results_rows` dan dipakai bersama oleh tampilan di layar
(`AssessmentViewSet.results`) dan file unduhan, sehingga angka di file selalu sama dengan layar.
"""

import csv
import io

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.tasks.gradebook import UTF8_BOM, format_number, roster_students

from .results import FAILED, NONE, PASSED, PENDING, REMEDIAL, final_result, max_score_of, percentage

XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
HEADER_FILL = PatternFill("solid", fgColor="1F8A4C")
HEADER_FONT = Font(bold=True, color="FFFFFF")
STATUS_FILLS = {
    PASSED: PatternFill("solid", fgColor="DCFCE7"),
    REMEDIAL: PatternFill("solid", fgColor="FEF3C7"),
    PENDING: PatternFill("solid", fgColor="FEF3C7"),
    FAILED: PatternFill("solid", fgColor="FEE2E2"),
}


def results_rows(assessment):
    """Setiap siswa kelas (plus siswa lama yang pernah mengerjakan) + semua pengerjaannya + hasil akhir."""
    attempts = list(
        assessment.attempts.select_related("student", "assessment")
        .prefetch_related("answers")
        .order_by("number")
    )
    by_student = {}
    for attempt in attempts:
        by_student.setdefault(attempt.student_id, []).append(attempt)
    max_score = max_score_of(assessment)
    rows = []
    for student in roster_students(assessment.teaching_assignment, attempts):
        mine = by_student.get(student.id, [])
        rows.append(
            {"student": student, "attempts": mine, "result": final_result(assessment, mine, max_score)}
        )
    return rows, max_score


def status_label(result, attempt):
    """Teks status untuk file (sama dengan label di layar guru, lihat utils/assessments.js)."""
    status = result["status"]
    if status == NONE:
        return "Sedang mengerjakan" if attempt else "Belum mengerjakan"
    if status == PENDING:
        return "Menunggu penilaian esai"
    if status == PASSED:
        return "Tuntas (remedial)" if result["passed_by_remedial"] else "Tuntas"
    if status == REMEDIAL:
        return "Remedial"
    if status == FAILED:
        return "Belum tuntas"
    return "Sudah dinilai"


def _time(moment):
    return timezone.localtime(moment).strftime("%d/%m/%Y %H:%M") if moment else ""


def _latest_submitted(attempts):
    submitted = [a for a in attempts if a.submitted_at]
    return submitted[-1] if submitted else None


def build_table(assessment):
    """Isi file: judul kolom + baris per siswa. Angka = float/None (diformat oleh tiap jenis file).

    Nilai per soal diambil dari pengerjaan TERBARU yang sudah dikumpulkan (remedial jika ada),
    sama dengan kolom "Nilai" di layar.
    """
    rows, max_score = results_rows(assessment)
    questions = list(assessment.questions.order_by("order", "id"))
    headers = [
        "No",
        "NIS",
        "Nama",
        "Status",
        f"Nilai (maks {format_number(max_score)})",
        "Nilai Skala 100",
        "Nilai Pengerjaan Utama",
        "Nilai Akhir",
        "KKM",
        "Remedial",
        "Dikumpulkan",
        "Terlambat",
        "Keluar Halaman",
        "Esai Belum Dinilai",
    ]
    question_headers = [f"Soal {n} ({format_number(q.points)})" for n, q in enumerate(questions, start=1)]
    table = []
    for number, row in enumerate(rows, start=1):
        attempts, result = row["attempts"], row["result"]
        latest = attempts[-1] if attempts else None
        done = _latest_submitted(attempts)
        points = {}
        ungraded = 0
        score = None
        if done:
            points = {answer.question_id: answer.points for answer in done.answers.all()}
            ungraded = sum(1 for value in points.values() if value is None)
            # Selama esai belum dinilai, nilai = nilai sementara (pilihan ganda + esai yang sudah dinilai).
            score = done.score if done.score is not None else sum(v for v in points.values() if v is not None)
            score = float(score)
        table.append(
            {
                "status": result["status"],
                "cells": [
                    number,
                    row["student"].nis or "",
                    row["student"].full_name,
                    status_label(result, latest),
                    score,
                    percentage(score, max_score) if score is not None else None,
                    result["first_score"],
                    result["final_score"],
                    result["passing_score"],
                    result["remedial_used"] if done else None,
                    _time(done.submitted_at) if done else "",
                    ("Ya" if done.is_late else "Tidak") if done else "",
                    done.violation_count if done else None,
                    ungraded if done else None,
                ]
                + [_number(points.get(q.id)) if done else None for q in questions],
            }
        )
    return {"headers": headers + question_headers, "rows": table, "max_score": max_score}


def _number(value):
    return float(value) if value is not None else None


def export_filename(assessment, extension):
    assignment = assessment.teaching_assignment
    # Karakter yang dilarang di nama file Windows dibuang agar unduhan tidak gagal.
    title = "".join(ch for ch in assessment.title if ch not in '\\/:*?"<>|').strip()[:80]
    return f"Nilai Asesmen {title} - {assignment.classroom.name}.{extension}"


def results_csv(assessment):
    """CSV pemisah titik koma, koma desimal, BOM UTF-8 (pola sama dengan rekap nilai tugas)."""
    data = build_table(assessment)
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(data["headers"])
    for row in data["rows"]:
        writer.writerow(
            [format_number(v) if isinstance(v, float) else ("" if v is None else v) for v in row["cells"]]
        )
    return UTF8_BOM + buffer.getvalue()


def results_xlsx(assessment):
    """Excel berjudul (identitas asesmen di atas tabel), kolom angka tetap angka agar bisa dihitung."""
    data = build_table(assessment)
    assignment = assessment.teaching_assignment
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Nilai"
    sheet["A1"] = f"Nilai Asesmen: {assessment.title}"
    sheet["A1"].font = Font(bold=True, size=14)
    info = [
        ("Kelas", assignment.classroom.name),
        ("Mata Pelajaran", assignment.subject.name),
        ("Tahun Ajaran", assignment.classroom.academic_year),
        ("Tenggat", _time(assessment.due_at)),
        ("Nilai Maksimal", data["max_score"]),
        ("KKM", assessment.passing_score if assessment.passing_score is not None else "-"),
        ("Diunduh", _time(timezone.now())),
    ]
    for offset, (label, value) in enumerate(info, start=2):
        sheet.cell(row=offset, column=1, value=label).font = Font(bold=True)
        sheet.cell(row=offset, column=2, value=value)

    header_row = len(info) + 3
    headers = data["headers"]
    for column, title in enumerate(headers, start=1):
        cell = sheet.cell(row=header_row, column=column, value=title)
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    status_column = headers.index("Status") + 1
    for offset, row in enumerate(data["rows"], start=1):
        for column, value in enumerate(row["cells"], start=1):
            cell = sheet.cell(row=header_row + offset, column=column, value=value)
            if isinstance(value, float):
                cell.number_format = "0.##"
        fill = STATUS_FILLS.get(row["status"])
        if fill:
            sheet.cell(row=header_row + offset, column=status_column).fill = fill

    for column, title in enumerate(headers, start=1):
        values = [str(row["cells"][column - 1] or "") for row in data["rows"]]
        width = max([len(v) for v in values] + [min(len(title), 16), 6])
        sheet.column_dimensions[get_column_letter(column)].width = min(width + 2, 40)
    sheet.row_dimensions[header_row].height = 32
    sheet.freeze_panes = sheet.cell(row=header_row + 1, column=4)
    sheet.auto_filter.ref = (
        f"A{header_row}:{get_column_letter(len(headers))}{header_row + max(len(data['rows']), 1)}"
    )

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
