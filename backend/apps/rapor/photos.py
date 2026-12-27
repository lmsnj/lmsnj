"""Pas foto 3x4 siswa buku induk (RPT-B05).

Setiap foto diperiksa isinya (bukan hanya nama file), diputar sesuai EXIF, dipotong di tengah ke rasio 3:4, lalu
diperkecil dan disimpan sebagai JPEG. Jadi foto dari HP yang besar tetap ringan, dan kotak FOTO 3X4 di Buku Induk
selalu terisi pas tanpa gambar gepeng.

Unggah massal lewat ZIP: nama file = NISN siswa (mis. 0100000132.jpg; folder di dalam ZIP diabaikan). Nol di depan
yang hilang (nama file dibuat dari angka Excel) tetap dikenali. Foto yang cocok disimpan, sisanya dilaporkan.
"""

import io
import os
import zipfile

from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

from apps.common.files import delete_file
from apps.common.images import ALLOWED_EXTENSIONS

from .models import ClassMember, Student

WIDTH, HEIGHT = 450, 600  # 3:4, cukup tajam untuk cetak 3x4 cm (+-380 dpi)
MAX_PHOTO_MB = 10  # sebelum dikompres (foto HP)
MAX_ZIP_MB = 100
MAX_FILES = 1000


def process(data):
    """Bytes gambar -> bytes JPEG 3:4. ValueError (pesan Indonesia) jika bukan gambar yang bisa dibaca."""
    if len(data) > MAX_PHOTO_MB * 1024 * 1024:
        raise ValueError(f"ukuran foto maksimal {MAX_PHOTO_MB} MB")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("JPEG", "PNG", "WEBP", "GIF"):
                raise ValueError("gunakan foto JPG, PNG, atau WEBP")
            image = ImageOps.exif_transpose(image).convert("RGB")
            # ImageOps.fit = potong di tengah ke rasio target lalu ubah ukuran
            image = ImageOps.fit(image, (WIDTH, HEIGHT), Image.Resampling.LANCZOS)
            output = io.BytesIO()
            image.save(output, "JPEG", quality=85, optimize=True)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("isi file bukan gambar yang valid")


def save_photo(student, data):
    """Pasang foto (bytes asli). File lama dihapus setelah foto baru tersimpan."""
    content = process(data)
    old = student.photo.name if student.photo else ""
    student.photo.save(f"{student.pk}.jpg", ContentFile(content), save=False)
    student.save(update_fields=["photo", "updated_at"])
    if old and old != student.photo.name:
        student.photo.storage.delete(old)


def remove_photo(student):
    if student.photo:
        delete_file(student.photo)
        student.photo = ""
        student.save(update_fields=["photo", "updated_at"])


def upload(student, file):
    """Unggah satu foto dari form (UploadedFile)."""
    if file is None:
        raise ValidationError({"file": "Pilih foto."})
    if os.path.splitext(file.name)[1].lower() not in ALLOWED_EXTENSIONS:
        raise ValidationError({"file": "Gunakan foto JPG, PNG, atau WEBP."})
    if file.size > MAX_PHOTO_MB * 1024 * 1024:
        raise ValidationError({"file": f"Ukuran foto maksimal {MAX_PHOTO_MB} MB."})
    try:
        save_photo(student, file.read())
    except ValueError as error:
        raise ValidationError({"file": f"Foto ditolak: {error}."})


def nisn_key(value):
    """Kunci pencocokan NISN: hanya angka, nol di depan diabaikan."""
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    return digits.lstrip("0")


def run_zip(school, file, dry_run=True):
    """{rows: [{file, status, message, student}], saved, matched, skipped}. status: ok | replace | error."""
    if file is None:
        raise ValidationError({"file": "Pilih file ZIP berisi foto."})
    if file.size > MAX_ZIP_MB * 1024 * 1024:
        raise ValidationError({"file": f"Ukuran ZIP maksimal {MAX_ZIP_MB} MB."})
    try:
        archive = zipfile.ZipFile(file)
    except zipfile.BadZipFile:
        raise ValidationError({"file": "File bukan ZIP yang valid."})

    students = {}
    for student in Student.objects.filter(school=school).exclude(nisn=""):
        students.setdefault(nisn_key(student.nisn), []).append(student)

    entries = []
    for info in archive.infolist():
        name = os.path.basename(info.filename)
        # lewati folder, file tersembunyi / bawaan macOS (__MACOSX/._x.jpg)
        if info.is_dir() or not name or name.startswith(".") or "__MACOSX" in info.filename:
            continue
        entries.append((name, info))
    if not entries:
        raise ValidationError({"file": "ZIP tidak berisi file foto."})
    if len(entries) > MAX_FILES:
        raise ValidationError({"file": f"ZIP berisi lebih dari {MAX_FILES} file; bagi menjadi beberapa ZIP."})

    rows, seen = [], {}
    for name, info in sorted(entries, key=lambda item: item[0].lower()):
        stem, ext = os.path.splitext(name)
        row = {"file": name, "status": "error", "message": "", "student": None}
        rows.append(row)
        if ext.lower() not in ALLOWED_EXTENSIONS:
            row["message"] = "Bukan foto JPG, PNG, atau WEBP."
            continue
        key = nisn_key(stem)
        found = students.get(key, []) if key else []
        if not found:
            row["message"] = "Tidak ada siswa dengan NISN ini (nama file harus NISN)."
            continue
        if len(found) > 1:
            row["message"] = "NISN dipakai lebih dari satu siswa: " + ", ".join(s.full_name for s in found)
            continue
        student = found[0]
        row["student"] = {"id": student.id, "full_name": student.full_name, "nisn": student.nisn}
        if key in seen:
            row["message"] = f"Foto siswa ini sudah ada di file {seen[key]}."
            row["student"] = None
            continue
        if info.file_size > MAX_PHOTO_MB * 1024 * 1024:
            row["message"] = f"Ukuran foto maksimal {MAX_PHOTO_MB} MB."
            continue
        try:
            content = process(archive.read(info))
        except ValueError as error:
            row["message"] = f"Foto ditolak: {error}."
            continue
        seen[key] = name
        row["status"] = "replace" if student.photo else "ok"
        row["message"] = "Mengganti foto lama." if student.photo else "Foto baru."
        if not dry_run:
            old = student.photo.name if student.photo else ""
            student.photo.save(f"{student.pk}.jpg", ContentFile(content), save=False)
            student.save(update_fields=["photo", "updated_at"])
            if old and old != student.photo.name:
                student.photo.storage.delete(old)

    matched = sum(1 for r in rows if r["status"] != "error")
    return {
        "dry_run": dry_run,
        "rows": rows,
        "matched": matched,
        "skipped": len(rows) - matched,
        "saved": 0 if dry_run else matched,
    }


def summary(school, academic_year):
    """Jumlah siswa & foto terunggah per rombel satu tahun ajaran: [{id, name, students, photos}]."""
    groups = {}
    members = (
        ClassMember.objects.filter(school=school, class_group__academic_year=academic_year)
        .select_related("class_group", "student")
        .order_by("class_group__grade", "class_group__name")
    )
    for member in members:
        group = member.class_group
        item = groups.setdefault(group.id, {"id": group.id, "name": group.name, "students": 0, "photos": 0})
        item["students"] += 1
        item["photos"] += 1 if member.student.photo else 0
    return list(groups.values())
