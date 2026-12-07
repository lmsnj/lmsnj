"""Template & impor Excel kelengkapan syarat kartu ujian.

Setiap pengguna mengunduh template berisi siswa di kelas yang boleh ia buka (admin & petugas: semua kelas
acara, wali kelas: kelasnya) dan HANYA kolom syarat yang boleh ia isi: syarat tambahan sesuai pemeriksanya,
plus "Persetujuan Wali Kelas" jika acara memakainya. Isinya = data saat ini, jadi cukup diubah seperlunya.

Aturan impor: sel kosong = tidak diubah; baris dicocokkan lewat kolom ID (cadangan: NIS); semua baris harus
benar (semua atau tidak sama sekali), lalu disimpan lewat `services.save_participants` (aturan hak akses sama
dengan isian di layar).
"""

import io
from decimal import Decimal, InvalidOperation

from django.db import transaction
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from rest_framework.exceptions import ValidationError

from apps.common.excel import Column, fill_data_sheet, normalize, open_workbook, sheet_rows

from . import services
from .models import ExamRequirementResult, RequirementKind

SHEET = "Syarat"
MAX_ROWS = 5000
YES, NO, NOT_APPLICABLE = "Sudah", "Belum", "Tidak berlaku"
# Isian lain yang juga diterima (huruf besar/kecil & spasi diabaikan).
YES_WORDS = {"sudah", "ya", "y", "v", "✓", "√", "1", "lunas", "ok", "ada", "hadir", "tuntas", "disetujui"}
NO_WORDS = {"belum", "tidak", "t", "x", "0", "no"}
NA_WORDS = {"tidak berlaku", "tb", "-", "n/a", "na"}
LOCKED_FILL = PatternFill("solid", fgColor="F1F5F9")


def _scope(event, user, classrooms):
    """Siswa (urut kelas, nama), syarat yang boleh diisi pengguna di tiap kelas, dan izin wali kelas."""
    classrooms = list(classrooms.select_related("homeroom_teacher").order_by("grade", "name"))
    requirements = list(event.requirements.prefetch_related("checkers"))
    students = []
    for classroom in classrooms:
        for student in classroom.students.filter(is_active=True).order_by("full_name"):
            students.append((student, classroom))
    editable = {
        classroom.id: {req.id for req in requirements if services.can_check(user, req, classroom)}
        for classroom in classrooms
    }
    homeroom = {
        classroom.id: event.require_homeroom_check
        and (user.is_admin_role or classroom.homeroom_teacher_id == user.id)
        for classroom in classrooms
    }
    mine = [req for req in requirements if any(req.id in ids for ids in editable.values())]
    return students, mine, requirements, editable, homeroom


def _columns(requirements, with_homeroom, all_requirements):
    """Kolom template. Judul syarat dibuat unik (judul kembar di acara ini diberi nomor id) karena dipakai
    saat membaca; kembar-tidaknya dihitung dari SEMUA syarat acara agar judulnya sama di setiap template."""
    columns = [
        Column("id", "ID", required=True, width=8),
        Column("classroom", "Kelas", width=14),
        Column("nis", "NIS", width=14, text=True),
        Column("full_name", "Nama", width=32),
    ]
    if with_homeroom:
        columns.append(Column("homeroom", "Persetujuan Wali Kelas", width=16, choices=[YES, NO]))
    reserved = {normalize(c.label) for c in columns} | {normalize("Persetujuan Wali Kelas")}
    counts = {}
    for req in all_requirements:
        counts[normalize(req.label)] = counts.get(normalize(req.label), 0) + 1
    for req in requirements:
        label = req.label
        if counts.get(normalize(label), 0) > 1 or normalize(label) in reserved:
            label = f"{req.label} ({req.id})"
        if req.kind == RequirementKind.NUMBER:
            minimum = f"{req.minimum.normalize():f}" if req.minimum is not None else ""
            title = f"{label} (angka, min. {minimum}{req.unit})" if minimum else f"{label} (angka)"
            column = Column(f"req{req.id}", title, width=22)
        else:
            choices = [YES, NO] + ([NOT_APPLICABLE] if req.allow_not_applicable else [])
            column = Column(f"req{req.id}", label, width=22, choices=choices)
        column.requirement = req
        columns.append(column)
    return columns


def build_template(event, user, classrooms):
    students, requirements, all_requirements, editable, homeroom = _scope(event, user, classrooms)
    with_homeroom = any(homeroom.values())
    if not requirements and not with_homeroom:
        raise ValidationError({"detail": "Tidak ada syarat di acara ini yang bisa Anda isi."})
    columns = _columns(requirements, with_homeroom, all_requirements)
    results = {
        (r.requirement_id, r.student_id): r
        for r in ExamRequirementResult.objects.filter(
            requirement__in=requirements, student__in=[s for s, _ in students]
        )
    }
    approved = set(event.participants.filter(homeroom_checked=True).values_list("student_id", flat=True))

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = SHEET
    fill_data_sheet(workbook, sheet, columns, max_rows=max(len(students), 1))
    for row, (student, classroom) in enumerate(students, start=2):
        values = {
            "id": student.id,
            "classroom": classroom.name,
            "nis": student.nis,
            "full_name": student.full_name,
        }
        locked = set()
        if with_homeroom:
            if homeroom[classroom.id]:
                values["homeroom"] = YES if student.id in approved else NO
            else:
                locked.add("homeroom")
        for req in requirements:
            key = f"req{req.id}"
            if req.id not in editable[classroom.id]:
                locked.add(key)
                continue
            values[key] = _cell_value(req, results.get((req.id, student.id)))
        for index, column in enumerate(columns, start=1):
            cell = sheet.cell(row=row, column=index, value=values.get(column.key))
            # Kolom yang tidak boleh diisi untuk siswa ini diberi warna abu-abu (diisi = ditolak saat impor).
            if column.key in locked or column.key in ("id", "classroom", "nis", "full_name"):
                cell.fill = LOCKED_FILL

    guide = workbook.create_sheet("Petunjuk", 0)
    lines = [
        f"Kelengkapan syarat kartu ujian: {event.name}",
        "",
        f"Isi di lembar '{SHEET}'. Baris sudah berisi data saat ini; ubah seperlunya lalu unggah kembali.",
        "Kolom berdropdown diisi Sudah / Belum (atau Tidak berlaku jika tersedia).",
        "Kolom angka diisi angka saja, mis. 92 atau 92,5. Boleh juga 'Tidak berlaku' jika syaratnya mengizinkan.",
        "Sel kosong = tidak diubah. Sel abu-abu = bukan tugas Anda, biarkan kosong.",
        "Jangan mengubah kolom ID, dan jangan menambah siswa baru (siswa dicocokkan lewat ID, cadangan NIS).",
        "Syarat yang belum diisi dianggap BELUM memenuhi.",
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


def _cell_value(requirement, result):
    if result and result.not_applicable and requirement.allow_not_applicable:
        return NOT_APPLICABLE
    if requirement.kind == RequirementKind.NUMBER:
        return float(result.value) if result and result.value is not None else None
    return YES if result and result.checked else NO


def _parse_check(text, allow_na):
    word = normalize(text)
    if word in NA_WORDS:
        if not allow_na:
            raise ValueError("tidak bisa diisi 'Tidak berlaku'")
        return {"checked": False, "not_applicable": True}
    if word in YES_WORDS:
        return {"checked": True, "not_applicable": False}
    if word in NO_WORDS:
        return {"checked": False, "not_applicable": False}
    raise ValueError(f"isi Sudah / Belum{' / Tidak berlaku' if allow_na else ''}, bukan '{text}'")


def _parse_number(text, allow_na):
    if normalize(text) in NA_WORDS:
        if not allow_na:
            raise ValueError("tidak bisa diisi 'Tidak berlaku'")
        return {"value": None, "not_applicable": True}
    try:
        value = Decimal(text.replace("%", "").replace(",", ".").strip())
    except InvalidOperation:
        raise ValueError(f"isi angka, bukan '{text}'")
    if value < 0 or value >= 100000:
        raise ValueError("angka harus 0 sampai 99999")
    return {"value": value.quantize(Decimal("0.01")), "not_applicable": False}


def _current(requirement, result):
    """Isian sekarang dalam bentuk yang sama dengan hasil _parse_* (untuk mendeteksi perubahan)."""
    if requirement.kind == RequirementKind.NUMBER:
        value = result.value if result else None
        return {"value": value, "not_applicable": bool(result and result.not_applicable)}
    return {
        "checked": bool(result and result.checked),
        "not_applicable": bool(result and result.not_applicable),
    }


def parse(event, user, classrooms, file):
    """Baca file. Mengembalikan (rows, records_by_classroom); rows hanya baris yang berubah/salah."""
    students, _, requirements, editable, homeroom = _scope(event, user, classrooms)
    # Semua kolom syarat acara dikenali (bukan hanya milik pengguna), agar isian di kolom yang bukan
    # tugasnya ditolak dengan pesan, bukan diam-diam diabaikan.
    columns = _columns(requirements, event.require_homeroom_check, requirements)
    workbook = open_workbook(file)
    sheet = workbook[SHEET] if SHEET in workbook.sheetnames else workbook.active
    data_rows = sheet_rows(sheet, columns, MAX_ROWS)
    workbook.close()
    if not data_rows:
        raise ValidationError({"file": f"Tidak ada data di lembar '{SHEET}'."})

    by_id = {str(student.id): (student, classroom) for student, classroom in students}
    by_nis = {}
    for student, classroom in students:
        if student.nis:
            by_nis.setdefault(student.nis, []).append((student, classroom))
    results = {
        (r.requirement_id, r.student_id): r
        for r in ExamRequirementResult.objects.filter(
            requirement__in=requirements, student__in=[s for s, _ in students]
        )
    }
    approved = set(event.participants.filter(homeroom_checked=True).values_list("student_id", flat=True))

    rows, records, seen = [], {}, set()
    for item in data_rows:
        data, errors, changes = item["data"], [], []
        found = by_id.get(data["id"].removesuffix(".0"))
        if found is None and not data["id"] and len(by_nis.get(data["nis"], [])) == 1:
            found = by_nis[data["nis"]][0]
        row = {
            "row": item["row"],
            "classroom": data["classroom"],
            "nis": data["nis"],
            "full_name": data["full_name"],
        }
        if found is None:
            row["errors"] = ["Siswa tidak ditemukan di kelas yang boleh Anda isi (periksa kolom ID / NIS)."]
            rows.append(row)
            continue
        student, classroom = found
        row.update(classroom=classroom.name, nis=student.nis or "", full_name=student.full_name)
        if student.id in seen:
            row["errors"] = ["Siswa ini muncul lebih dari sekali di file."]
            rows.append(row)
            continue
        seen.add(student.id)
        record = {"student": student}

        if data.get("homeroom"):
            if not homeroom.get(classroom.id):
                errors.append("Persetujuan Wali Kelas: bukan tugas Anda untuk kelas ini (kosongkan).")
            else:
                try:
                    checked = _parse_check(data["homeroom"], False)["checked"]
                    if checked != (student.id in approved):
                        record["homeroom_checked"] = checked
                        changes.append(f"Wali kelas: {YES if checked else NO}")
                except ValueError as error:
                    errors.append(f"Persetujuan Wali Kelas: {error}.")

        entries = []
        for column in columns:
            req = getattr(column, "requirement", None)
            text = data.get(column.key, "")
            if req is None or not text:
                continue
            if req.id not in editable[classroom.id]:
                errors.append(f"{req.label}: bukan tugas Anda untuk kelas ini (kosongkan).")
                continue
            try:
                parsed = (_parse_number if req.kind == RequirementKind.NUMBER else _parse_check)(
                    text, req.allow_not_applicable
                )
            except ValueError as error:
                errors.append(f"{req.label}: {error}.")
                continue
            if parsed != _current(req, results.get((req.id, student.id))):
                entries.append({"requirement": req.id, **parsed})
                changes.append(f"{req.label}: {_describe(parsed, req)}")
        if entries:
            record["requirements"] = entries

        row["changes"] = "; ".join(changes)
        row["errors"] = errors
        if errors or changes:
            rows.append(row)
        if changes and not errors:
            records.setdefault(classroom.id, (classroom, []))[1].append(record)
    if not rows:
        raise ValidationError({"file": "Tidak ada perubahan dibanding data sekarang."})
    return rows, records


def _describe(parsed, requirement):
    if parsed["not_applicable"]:
        return NOT_APPLICABLE
    if requirement.kind == RequirementKind.NUMBER:
        return f"{parsed['value'].normalize():f}{requirement.unit}"
    return YES if parsed["checked"] else NO


@transaction.atomic
def save(event, user, records):
    """Simpan semua perubahan (per kelas lewat aturan yang sama dengan layar). Mengembalikan jumlah siswa."""
    total = 0
    for classroom, items in records.values():
        total += services.save_participants(event, classroom, items, user)
    return total
