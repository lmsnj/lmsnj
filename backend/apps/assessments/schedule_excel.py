"""Template & impor Excel Jadwal Ujian (panitia/admin).

Template berisi SEMUA asesmen sekolah aktif (urut kelas, mapel) dengan jadwal saat ini. Panitia mengisi
Tanggal Ujian + Jam Mulai + Jam Selesai (dibuka & tenggat di hari yang sama), Durasi (opsional), dan
Terbitkan (Ya/Tidak), lalu mengunggah kembali.

Aturan impor (sama dengan halaman Jadwal Ujian):
- baris dicocokkan lewat kolom ID; sel kosong = tidak diubah; hanya baris yang berubah/salah ditampilkan;
- Tanggal, Jam Mulai, Jam Selesai diisi bersama; jadwal yang diatur lewat file ini terkunci bagi guru
  (`scheduled_by`), sama dengan tombol Terapkan;
- aturan sekolah (`services.schedule_errors`) dan syarat terbit (`ensure_publishable`) diperiksa per baris;
- semua atau tidak sama sekali.
"""

import io
import re
from datetime import datetime, time

from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from rest_framework.exceptions import ValidationError

from apps.common.excel import Column, fill_data_sheet, normalize, open_workbook, sheet_rows
from apps.school_settings.services import SettingReader

from .services import ensure_publishable, schedule_errors

SHEET = "Jadwal"
MAX_ROWS = 2000
YES, NO = "Ya", "Tidak"
INFO_FILL = PatternFill("solid", fgColor="F1F5F9")
INFO_KEYS = ("classroom", "subject", "title", "status", "current")

COLUMNS = [
    Column("id", "ID", required=True, width=8),
    Column("classroom", "Kelas", width=14),
    Column("subject", "Mapel", width=26),
    Column("title", "Judul Asesmen", width=44),
    Column("status", "Status", width=9),
    Column("current", "Jadwal Sekarang", width=34),
    Column("date", "Tanggal Ujian", width=15, text=True),
    Column("start", "Jam Mulai", width=11, text=True),
    Column("end", "Jam Selesai", width=12, text=True),
    Column("duration", "Durasi (menit)", width=14),
    Column("publish", "Terbitkan", width=11, choices=[YES, NO]),
]


def school_assessments(user, school):
    from .views import assessments_for  # hindari impor melingkar

    return (
        assessments_for(user, school)
        .select_related("teaching_assignment__classroom__school", "teaching_assignment__subject")
        .prefetch_related("questions")
        .order_by("teaching_assignment__classroom__grade", "teaching_assignment__classroom__name", "title")
    )


def _local(value):
    return timezone.localtime(value) if value else None


def _current_text(a):
    opens, due = _local(a.opens_at), _local(a.due_at)
    first = f"Dibuka {opens:%d/%m/%Y %H.%M}" if opens else "Langsung saat terbit"
    return f"{first} · tenggat {due:%d/%m/%Y %H.%M}"


def build_template(user, school):
    assessments = list(school_assessments(user, school))
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = SHEET
    fill_data_sheet(workbook, sheet, COLUMNS, max_rows=max(len(assessments), 1) + 50)
    for row, a in enumerate(assessments, start=2):
        opens, due = _local(a.opens_at), _local(a.due_at)
        values = {
            "id": a.id,
            "classroom": a.teaching_assignment.classroom.name,
            "subject": a.teaching_assignment.subject.name,
            "title": a.title,
            "status": "Terbit" if a.is_published else "Draf",
            "current": _current_text(a),
            "duration": a.duration_minutes,
        }
        # Jadwal satu hari diisi ulang apa adanya; jadwal lama (lintas hari / tanpa jam buka) dikosongkan.
        if opens and opens.date() == due.date():
            values.update(date=f"{opens:%d/%m/%Y}", start=f"{opens:%H:%M}", end=f"{due:%H:%M}")
        for index, column in enumerate(COLUMNS, start=1):
            cell = sheet.cell(row=row, column=index, value=values.get(column.key))
            if column.key in INFO_KEYS or column.key == "id":
                cell.fill = INFO_FILL
    sheet.freeze_panes = "B2"

    guide = workbook.create_sheet("Petunjuk", 0)
    lines = [
        "Jadwal Ujian (SAS) — diisi panitia/admin",
        "",
        f"Isi di lembar '{SHEET}'. Setiap baris = satu asesmen di satu kelas; kolom abu-abu hanya keterangan.",
        "Tanggal Ujian: tanggal/bulan/tahun, mis. 16/12/2026.",
        "Jam Mulai: jam paling awal siswa boleh menekan Mulai, mis. 07:30 (boleh 07.30).",
        "Jam Selesai: batas akhir di hari yang sama, mis. 12:00. Setelah jam ini siswa tidak bisa mulai lagi,",
        "   dan yang masih mengerjakan berhenti otomatis.",
        "Tanggal, Jam Mulai, dan Jam Selesai diisi bersamaan. Kosongkan ketiganya jika jadwal tidak diubah.",
        "Durasi (menit): lama mengerjakan per siswa (5-300). Kosong = tidak diubah.",
        "Terbitkan: Ya = terlihat siswa (mulai sesuai jadwal), Tidak = jadikan draf, kosong = tidak diubah.",
        "   Asesmen tanpa soal atau kunci jawaban tidak bisa diterbitkan.",
        "Jangan mengubah kolom ID dan jangan menambah baris baru.",
        "Asesmen yang dijadwalkan lewat file ini terkunci bagi guru (info hanya bisa dilihat), sama seperti",
        "   tombol Terapkan di halaman Jadwal Ujian. Jika ada satu baris salah, tidak ada yang disimpan.",
    ]
    for row, text in enumerate(lines, start=1):
        guide.cell(row=row, column=1, value=text).font = Font(bold=row == 1, size=13 if row == 1 else 11)
    guide.column_dimensions["A"].width = 110
    workbook.active = workbook.index(sheet)
    sheet.sheet_view.tabSelected = True
    guide.sheet_view.tabSelected = False

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def parse_date(text):
    """'16/12/2026', '16-12-2026', '2026-12-16' (atau tanggal Excel '2026-12-16 00:00:00') -> date."""
    text = text.strip().split(" ")[0]
    for pattern in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    raise ValueError(f"Tanggal Ujian '{text}' tidak dikenali (contoh: 16/12/2026).")


def parse_time(text, label):
    """'07:30', '7.30', '07:30:00', '730' -> time."""
    match = re.fullmatch(r"(\d{1,2})[:.]?(\d{2})(?:[:.]\d{2})?", text.strip())
    if match:
        hour, minute = int(match.group(1)), int(match.group(2))
        if hour < 24 and minute < 60:
            return time(hour, minute)
    raise ValueError(f"{label} '{text}' tidak dikenali (contoh: 07:30).")


def parse(user, school, file):
    """Baca file. Mengembalikan (rows, records); rows hanya baris yang berubah atau salah."""
    workbook = open_workbook(file)
    sheet = workbook[SHEET] if SHEET in workbook.sheetnames else workbook.active
    data_rows = sheet_rows(sheet, COLUMNS, MAX_ROWS)
    workbook.close()
    if not data_rows:
        raise ValidationError({"file": f"Tidak ada data di lembar '{SHEET}'."})

    by_id = {str(a.id): a for a in school_assessments(user, school)}
    readers = {}
    now = timezone.now()
    rows, records, seen = [], [], set()
    for item in data_rows:
        data, errors, changes = item["data"], [], []
        assessment = by_id.get(data["id"].removesuffix(".0"))
        row = {"row": item["row"], "classroom": data["classroom"], "title": data["title"]}
        if assessment is None:
            row.update(errors=["Asesmen tidak ditemukan di sekolah ini (periksa kolom ID)."], changes="")
            rows.append(row)
            continue
        row.update(classroom=assessment.teaching_assignment.classroom.name, title=assessment.title)
        if assessment.id in seen:
            row.update(errors=["Asesmen ini muncul lebih dari sekali di file."], changes="")
            rows.append(row)
            continue
        seen.add(assessment.id)

        opens, due = assessment.opens_at, assessment.due_at
        duration, published = assessment.duration_minutes, assessment.is_published
        filled = [data["date"], data["start"], data["end"]]
        if any(filled) and not all(filled):
            errors.append(
                "Isi Tanggal Ujian, Jam Mulai, dan Jam Selesai bersamaan (atau kosongkan ketiganya)."
            )
        elif all(filled):
            try:
                day = parse_date(data["date"])
                zone = timezone.get_current_timezone()
                opens = timezone.make_aware(
                    datetime.combine(day, parse_time(data["start"], "Jam Mulai")), zone
                )
                due = timezone.make_aware(datetime.combine(day, parse_time(data["end"], "Jam Selesai")), zone)
                if due <= opens:
                    errors.append("Jam Selesai harus setelah Jam Mulai.")
                elif (opens, due) != (assessment.opens_at, assessment.due_at) and due <= now:
                    errors.append("Jam Selesai sudah lewat. Isi jadwal yang akan datang.")
            except ValueError as error:
                errors.append(str(error))
        if data["duration"]:
            try:
                duration = int(float(data["duration"].replace(",", ".")))
                if not 5 <= duration <= 300:
                    raise ValueError
            except ValueError:
                errors.append("Durasi harus angka 5 sampai 300 menit.")
        if data["publish"]:
            word = normalize(data["publish"])
            if word in ("ya", "y", "terbit", "terbitkan", "1"):
                published = True
            elif word in ("tidak", "t", "draf", "draft", "0"):
                published = False
            else:
                errors.append(f"Terbitkan diisi Ya atau Tidak, bukan '{data['publish']}'.")

        if not errors:
            assignment = assessment.teaching_assignment
            school_of = assignment.classroom.school
            reader = readers.setdefault(school_of.pk, SettingReader(school_of))
            problem = schedule_errors(assignment, opens, due, published, reader)
            if problem:
                errors.append(next(iter(problem.values())))
            if published and not assessment.is_published:
                try:
                    ensure_publishable(assessment)
                except ValidationError as exc:
                    message = next(iter(exc.detail.values()))
                    errors.append(str(message[0] if isinstance(message, list) else message))

        schedule_changed = (opens, due) != (assessment.opens_at, assessment.due_at)
        if schedule_changed:
            changes.append(f"Jadwal: {_local(opens):%d/%m/%Y %H.%M}–{_local(due):%H.%M}")
        if duration != assessment.duration_minutes:
            changes.append(f"Durasi: {duration} menit")
        if published != assessment.is_published:
            changes.append("Terbitkan" if published else "Jadikan draf")
        if not changes and not errors:
            continue  # tidak berubah
        row.update(changes=", ".join(changes), errors=errors)
        rows.append(row)
        if not errors:
            records.append(
                {
                    "assessment": assessment,
                    "opens_at": opens,
                    "due_at": due,
                    "duration_minutes": duration,
                    "is_published": published,
                    "lock": schedule_changed or duration != assessment.duration_minutes,
                }
            )
    if not rows:
        raise ValidationError({"file": "Tidak ada perubahan di file ini."})
    return rows, records


def save(records, user):
    """Simpan semua baris (dipanggil hanya jika semua baris benar)."""
    with transaction.atomic():
        for record in records:
            assessment = record["assessment"]
            fields = ["opens_at", "due_at", "duration_minutes", "is_published", "updated_at"]
            for field in fields[:-1]:
                setattr(assessment, field, record[field])
            if record["lock"]:
                # Jadwal dari panitia: terkunci bagi guru, sama dengan tombol Terapkan.
                assessment.scheduled_by = user
                fields.append("scheduled_by")
            assessment.save(update_fields=fields)
    return len(records)
