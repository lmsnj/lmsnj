"""Ekspor laporan Monitoring ke Excel (untuk supervisi). Versi cetak/PDF dibuat di frontend
(/cetak/monitoring) dengan kop & blok tanda tangan."""

import io

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="1F8A4C")
HEADER_FONT = Font(bold=True, color="FFFFFF")


def _time(moment):
    return timezone.localtime(moment).strftime("%d/%m/%Y %H:%M") if moment else "-"


def _date(day):
    return day.strftime("%d/%m/%Y") if day else "-"


def _table(sheet, headers, rows, start_row=1):
    for column, title in enumerate(headers, start=1):
        cell = sheet.cell(row=start_row, column=column, value=title)
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for offset, row in enumerate(rows, start=1):
        for column, value in enumerate(row, start=1):
            sheet.cell(row=start_row + offset, column=column, value=value)
    for column, title in enumerate(headers, start=1):
        width = max([len(str(title))] + [len(str(row[column - 1] or "")) for row in rows] + [8])
        sheet.column_dimensions[get_column_letter(column)].width = min(width + 2, 60)
    sheet.freeze_panes = sheet.cell(row=start_row + 1, column=1)


def _percent(value):
    return "-" if value is None else f"{value}%"


def build_workbook(school, summary, progress, alerts):
    period = summary["period"]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Ringkasan"
    sheet["A1"] = f"Laporan Monitoring Guru – {school.name}"
    sheet["A1"].font = Font(bold=True, size=14)
    sheet["A2"] = f"Periode: {_date(period['date_from'])} s.d. {_date(period['date_to'])}"
    lines = [
        ("Jumlah guru", summary["teacher_total"]),
        ("Guru berstatus tertinggi", summary["teacher_active"]),
        ("Pertemuan terjadwal", summary["meetings_scheduled"]),
        ("Pertemuan yang presensinya diisi", summary["meetings_recorded"]),
        ("Persentase presensi diisi", _percent(summary["attendance_filled_rate"])),
        ("JP terjadwal", summary["jp_scheduled"]),
        ("JP terlaksana", summary["jp_recorded"]),
        ("Persentase JP terlaksana", _percent(summary["jp_rate"])),
        ("Materi dibuat", summary["totals"]["materi"]),
        ("Tugas diberikan", summary["totals"]["tugas"]),
        ("Penilaian diinput", summary["totals"]["nilai"]),
        ("Kuis & asesmen", summary["totals"]["kuis"]),
    ]
    lines += [(f"Status {s['label'] or 'Tanpa jadwal'}", s["count"]) for s in summary["statuses"]]
    _table(sheet, ["Uraian", "Jumlah"], lines, start_row=4)
    sheet.freeze_panes = None

    teachers = workbook.create_sheet("Progres Guru")
    indicators = progress["indicators"]
    headers = [
        "Nama Guru",
        "NIP",
        "Kelas – Mapel",
        "Pertemuan Terjadwal",
        "Presensi Diisi",
        "JP Terjadwal",
        "JP Terlaksana",
        "% JP",
        "JP Resmi x Pekan",
        "Materi",
        "Tugas",
        "Penilaian",
        "Kuis",
        *[f"{i['label']} ({i['weight']}%)" for i in indicators],
        "Skor",
        "Status",
        "Aktivitas Terakhir",
    ]
    rows = []
    for row in progress["teachers"]:
        rates = {item["code"]: item["rate"] for item in row["indicators"]}
        rows.append(
            [
                row["full_name"],
                row["nip"] or "",
                "; ".join(row["assignments"]),
                row["meetings_scheduled"],
                row["meetings_recorded"],
                row["jp"]["scheduled"],
                row["jp"]["recorded"],
                _percent(row["jp"]["rate"]),
                "-" if row["jp"]["official"] is None else row["jp"]["official"],
                row["counts"]["materi"],
                row["counts"]["tugas"],
                row["counts"]["nilai"],
                row["counts"]["kuis"],
                *[_percent(rates.get(i["code"])) for i in indicators],
                "-" if row["score"] is None else row["score"],
                row["status"] or "Tanpa jadwal",
                _time(row["last_activity"]),
            ]
        )
    _table(teachers, headers, rows)

    warnings = workbook.create_sheet("Peringatan")
    rows = [
        ["Guru tanpa aktivitas", t["full_name"], f"Terakhir: {_time(t['last_activity'])}"]
        for t in alerts["idle_teachers"]
    ]
    rows += [
        ["JP terlaksana rendah", t["full_name"], f"{t['recorded']} dari {t['scheduled']} JP ({t['rate']}%)"]
        for t in alerts["low_jp"]
    ]
    rows += [
        ["Presensi belum diisi", m["teacher"], f"{m['subject']} – {m['classroom']}, {_date(m['date'])}"]
        for m in alerts["missing_attendance"]
    ]
    rows += [
        ["Kelas tanpa nilai baru", c["name"], f"Nilai terakhir: {_time(c['last_grade_at'])}"]
        for c in alerts["stale_classrooms"]
    ]
    rows += [
        ["Kehadiran siswa rendah", s["full_name"], f"{s['classroom'] or '-'}: {s['attendance_rate']}%"]
        for s in alerts["low_attendance"]
    ]
    _table(warnings, ["Jenis", "Nama", "Keterangan"], rows)

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
