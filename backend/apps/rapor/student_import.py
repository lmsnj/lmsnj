"""Impor Buku Induk dari Excel (RPT-B02, B03).

Sumber: file DATA PESERTA DIDIK (satu sheet per rombel) atau sheet DATA PESERTA DIDIK di file rapor.
Baris judul dicari otomatis (baris yang memuat "NAMA" dan "NISN"), termasuk judul dua tingkat
(mis. "TEMPAT, TANGGAL LAHIR" -> "TEMPAT" | "TANGGAL"). Kolom dikenali dari teks judulnya, jadi urutan
kolom boleh berbeda antar file.

Aturan:
- Baris bermasalah TIDAK disimpan dan dilaporkan per baris; baris lain tetap disimpan (laporan:
  dibuat, diperbarui, dilewati, error).
- NISN / nomor induk kembar (di dalam file atau dengan siswa lain di database) = error untuk SEMUA
  baris yang memakainya, agar diperbaiki dulu.
- Siswa dicocokkan lewat NISN, cadangannya nomor induk + nama. Cocok = diperbarui (sel kosong di file
  tidak menghapus isi lama); tidak cocok = dibuat baru.
- Mode periksa (dry_run) menjalankan semuanya lalu membatalkan transaksi.
"""

import re
from dataclasses import dataclass, field

from django.db import transaction

from apps.common.excel import open_workbook

from . import students
from .models import ClassGroup, ClassMember, Student

MAX_ROWS = 2000
HEADER_SCAN_ROWS = 20


def norm(value):
    return re.sub(r"[^A-Z0-9/ ]", " ", students.text(value).upper()).split()


def has(words, *options):
    joined = " ".join(words)
    return any(re.search(rf"\b{option}\b", joined) for option in options)


def classify(label):
    """Teks judul kolom -> nama field buku induk (None = tidak dipakai, mis. kolom No)."""
    w = norm(label)
    if not w:
        return None
    if has(w, "NISN"):
        return "nisn"
    if has(w, "PEKERJAAN"):
        if has(w, "AYAH"):
            return "father_job"
        if has(w, "IBU"):
            return "mother_job"
        if has(w, "WALI"):
            return "guardian_job"
        return None
    phone = has(w, "TELEPON", "TELP", "TLP", "HP", "TELPON", "WA")
    address = has(w, "ALAMAT")
    if phone or address:
        if has(w, "WALI") and not has(w, "WALI KELAS"):
            return "guardian_phone" if phone else "guardian_address"
        if has(w, "ORANG TUA", "ORTU", "ORANGTUA"):
            return "parent_phone" if phone else "parent_address"
        return "phone" if phone else "address"
    if has(w, "AYAH"):
        return "father_name"
    if has(w, "IBU"):
        return "mother_name"
    if has(w, "WALI") and not has(w, "WALI KELAS"):
        return "guardian_name"
    if has(w, "DITERIMA", "DI KELAS", "PADA TANGGAL"):
        return "accepted_date" if has(w, "TANGGAL", "TGL") else "accepted_grade"
    if has(w, "TEMPAT") and has(w, "TANGGAL", "TGL"):
        # judul satu tingkat "TEMPAT, TANGGAL LAHIR" (isi "Kota, 12 Mei 2009") ditangani terpisah;
        # judul dua tingkat menghasilkan "... TEMPAT" / "... TANGGAL" (kata terakhir = sub-judul).
        if w[-1] == "TEMPAT":
            return "birth_place"
        if w[-1] in ("TANGGAL", "TGL"):
            return "birth_date"
        return "birth_place_date"
    if has(w, "TEMPAT"):
        return "birth_place"
    if has(w, "TANGGAL", "TGL") and has(w, "LAHIR"):
        return "birth_date"
    if has(w, "JENIS KELAMIN", "JK", "L/P", "KELAMIN"):
        return "gender"
    if has(w, "AGAMA"):
        return "religion"
    if has(w, "STATUS"):
        return "family_status"
    if has(w, "ANAK KE", "ANAK"):
        return "child_order"
    if has(w, "SEKOLAH ASAL", "ASAL SEKOLAH", "ASAL"):
        return "previous_school"
    if has(w, "NIS", "INDUK", "NIPD"):
        return "nis"
    if has(w, "NAMA"):
        return "full_name"
    return None


def split_birth(value):
    """ "Probolinggo, 12 Mei 2009" -> ("Probolinggo", date)."""
    raw = students.text(value)
    if not raw:
        return "", None
    place, _, rest = raw.rpartition(",")
    if not place:
        return raw, None
    return place.strip(), students.clean_date(rest.strip())


@dataclass
class Row:
    sheet: str
    number: int
    values: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    action: str = ""
    student_id: int | None = None

    def report(self):
        return {
            "sheet": self.sheet,
            "row": self.number,
            "full_name": self.values.get("full_name", ""),
            "nis": self.values.get("nis", ""),
            "nisn": self.values.get("nisn", ""),
            "action": "error" if self.errors else self.action,
            "errors": self.errors,
        }


def find_header(rows):
    """(indeks baris judul, label kolom, baris data pertama). Judul dua tingkat digabung."""
    for index, row in enumerate(rows[:HEADER_SCAN_ROWS]):
        words = [" ".join(norm(cell)) for cell in row]
        if any("NISN" in w for w in words) and any(re.search(r"\bNAMA\b", w) for w in words):
            labels = [students.text(cell) for cell in row]
            next_row = rows[index + 1] if index + 1 < len(rows) else []
            nisn_col = next(i for i, w in enumerate(words) if "NISN" in w)
            sub = [students.text(c) for c in next_row]
            is_sub = (
                nisn_col >= len(sub) or not sub[nisn_col] or not any(ch.isdigit() for ch in sub[nisn_col])
            ) and sum(1 for c in sub if c and not c.isdigit()) >= 2
            start = index + 1
            if is_sub:
                carried = ""
                merged = []
                for i in range(max(len(labels), len(sub))):
                    top = labels[i] if i < len(labels) else ""
                    carried = top or carried
                    below = sub[i] if i < len(sub) else ""
                    merged.append(f"{carried} {below}".strip() if below else top)
                labels = merged
                start = index + 2
            return labels, start
    return None, None


def is_number_row(values):
    """Baris penomoran kolom (1, 2, 3, ...) di bawah judul."""
    filled = [v for v in values if v not in ("", None)]
    return len(filled) >= 3 and all(students.text(v).isdigit() and int(students.text(v)) < 60 for v in filled)


PARENT_FIELDS = {"father_name", "mother_name", "parent_address", "father_job", "mother_job"}


def read_sheet(sheet):
    rows = [list(r) for r in sheet.iter_rows(values_only=True, max_row=MAX_ROWS + HEADER_SCAN_ROWS)]
    labels, start = find_header(rows)
    if labels is None:
        return None, [], []
    columns = {}
    previous = None
    for index, label in enumerate(labels):
        name = classify(label)
        if name == "phone" and previous:
            # Judul "NOMOR TELEPON" sering dipakai berulang: kolom telepon sesudah data orang tua / wali
            # adalah telepon orang tua / wali.
            if previous.startswith("guardian_"):
                name = "guardian_phone"
            elif previous in PARENT_FIELDS:
                name = "parent_phone"
        if name and name not in columns:
            columns[name] = index
        if name:
            previous = name
    parsed = []
    for offset, raw in enumerate(rows[start:], start=start + 1):
        if is_number_row(raw):
            continue
        name_index = columns.get("full_name")
        if name_index is None or name_index >= len(raw) or not students.text(raw[name_index]):
            continue
        row = Row(sheet=sheet.title, number=offset)
        for name, index in columns.items():
            value = raw[index] if index < len(raw) else None
            try:
                if name == "birth_place_date":
                    row.values["birth_place"], row.values["birth_date"] = split_birth(value)
                else:
                    row.values[name] = students.clean_field(name, value)
            except ValueError as error:
                row.errors.append(f"{students.LABELS.get(name, 'Tempat, tanggal lahir')}: {error}")
        parsed.append(row)
    unknown = [labels[i] for i in range(len(labels)) if labels[i] and classify(labels[i]) is None]
    return columns, parsed, unknown


def mark_duplicates(rows, school):
    """Nomor kembar di dalam file & dengan siswa lain di database -> error di setiap baris pemakainya."""
    groups = []
    for key, label in (("nisn", "NISN"), ("nis", "Nomor induk")):
        seen = {}
        for row in rows:
            value = row.values.get(key)
            if key == "nis":
                value = students.nis_key(value)
            if value:
                seen.setdefault(value, []).append(row)
        for value, users in seen.items():
            if len(users) > 1:
                where = ", ".join(f"{r.sheet} baris {r.number} ({r.values.get('full_name')})" for r in users)
                for r in users:
                    r.errors.append(f"{label} {value} dipakai {len(users)} siswa di file: {where}.")
                groups.append(
                    {"field": key, "label": label, "value": value, "rows": [r.report() for r in users]}
                )
    return groups


def find_existing(school, values):
    if values.get("nisn"):
        found = Student.objects.filter(school=school, nisn=values["nisn"]).first()
        if found:
            return found
    if values.get("nis") and values.get("full_name"):
        same = Student.objects.filter(students.same_nis(values["nis"]), school=school)
        found = [s for s in same if letters(s.full_name) == letters(values["full_name"])]
        if len(found) == 1:
            return found[0]
    return find_incomplete(school, values)


def letters(name):
    """Nama tanpa titik/spasi/huruf besar: "M.contoh Siswa" = "M. Contoh Siswa"."""
    return re.sub(r"[\W_]+", "", name or "").casefold()


def find_incomplete(school, values):
    """Siswa dari akun LMS yang nomor induknya kosong atau berisi NISN: dicocokkan lewat nama, hanya jika satu-satunya.
    Tanpa ini siswa yang sama tercatat dua kali di buku induk."""
    name = letters(values.get("full_name"))
    if not name:
        return None
    found = [s for s in Student.objects.filter(school=school) if letters(s.full_name) == name]
    if len(found) != 1 or found[0].nisn:
        return None
    nis = students.nis_key(found[0].nis)
    is_nisn = bool(nis) and nis.lstrip("0") == str(values.get("nisn") or "").lstrip("0")
    return found[0] if not nis or is_nisn else None


def save_row(school, row, linked):
    """Buat/perbarui satu siswa. Kembar dengan siswa LAIN di database = error (tidak disimpan)."""
    existing = find_existing(school, row.values)
    clash = students.duplicates_in_db(
        school, row.values.get("nisn"), row.values.get("nis"), exclude_id=getattr(existing, "pk", None)
    )
    for key, names in clash.items():
        label = "NISN" if key == "nisn" else "Nomor induk"
        row.errors.append(f"{label} {row.values[key]} sudah dipakai {', '.join(names)} di buku induk.")
    if row.errors:
        return None
    if existing is None:
        student = Student(school=school, **{k: v for k, v in row.values.items() if v not in ("", None)})
        student.user = students.match_account(school, student.nis, student.full_name, linked)
        student.save()
        row.action = "created"
    else:
        changes = {k: v for k, v in row.values.items() if v not in ("", None) and getattr(existing, k) != v}
        if existing.user_id is None:
            account = students.match_account(
                school, row.values.get("nis"), row.values.get("full_name"), linked
            )
            if account:
                changes["user"] = account
        for key, value in changes.items():
            setattr(existing, key, value)
        if changes:
            existing.save()
        student = existing
        row.action = "updated" if changes else "skipped"
    if student.user_id:
        linked.add(student.user_id)
    row.student_id = student.pk
    return student


def add_to_class_group(school, student, sheet_title, academic_year, summary):
    """Opsional: masukkan siswa ke rombel bernama sama dengan nama sheet di tahun ajaran itu."""
    group = ClassGroup.objects.filter(
        school=school, academic_year=academic_year, name__iexact=sheet_title
    ).first()
    if group is None:
        summary["missing_groups"].add(sheet_title)
        return
    in_year = ClassMember.objects.filter(student=student, class_group__academic_year=academic_year)
    if in_year.exclude(class_group=group).exists():
        return
    if not in_year.exists():
        number = (group.members.order_by("-number").values_list("number", flat=True).first() or 0) + 1
        ClassMember.objects.create(school=school, class_group=group, student=student, number=number)
        summary["members_added"] += 1


def run_import(school, file, sheets=None, dry_run=True, academic_year=None):
    """sheets: daftar nama sheet (kosong = semua sheet yang punya judul DATA PESERTA DIDIK)."""
    workbook = open_workbook(file)
    wanted = {s.strip().lower() for s in (sheets or []) if s.strip()}
    rows, sheet_reports = [], []
    for sheet in workbook.worksheets:
        if wanted and sheet.title.strip().lower() not in wanted:
            continue
        columns, parsed, unknown = read_sheet(sheet)
        if columns is None:
            if wanted:
                sheet_reports.append(
                    {"sheet": sheet.title, "rows": 0, "error": "Judul kolom NAMA & NISN tidak ditemukan."}
                )
            continue
        sheet_reports.append(
            {
                "sheet": sheet.title,
                "rows": len(parsed),
                "columns": sorted(columns),
                "unknown_columns": unknown,
                "missing_columns": [
                    n
                    for n in students.FIELD_NAMES
                    if n not in columns
                    and not (n in ("birth_place", "birth_date") and "birth_place_date" in columns)
                ],
            }
        )
        rows.extend(parsed)
    workbook.close()
    duplicates = mark_duplicates(rows, school)
    summary = {
        "created": 0,
        "updated": 0,
        "skipped": 0,
        "errors": 0,
        "members_added": 0,
        "missing_groups": set(),
    }
    with transaction.atomic():
        linked = set()
        for row in rows:
            if row.errors:
                continue
            student = save_row(school, row, linked)
            if student and academic_year:
                add_to_class_group(school, student, row.sheet, academic_year, summary)
        for row in rows:
            if row.errors:
                summary["errors"] += 1
            else:
                summary[row.action] += 1
        if dry_run:
            transaction.set_rollback(True)
    summary["missing_groups"] = sorted(summary["missing_groups"])
    return {
        "dry_run": dry_run,
        "summary": summary,
        "sheets": sheet_reports,
        "duplicates": duplicates,
        "rows": [row.report() for row in rows],
    }


def sheet_names(file):
    workbook = open_workbook(file)
    names = [sheet.title for sheet in workbook.worksheets]
    workbook.close()
    return names
