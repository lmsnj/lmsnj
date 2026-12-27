"""Aturan isian Buku Induk (RPT-B01, B03): dipakai form (serializer) dan impor Excel, agar sama persis.

Fungsi `clean_*` menerima teks/angka/tanggal mentah dan mengembalikan nilai yang disimpan, atau
melempar ValueError berisi pesan berbahasa Indonesia.
"""

import re
from datetime import date, datetime

from django.db.models import Q

from apps.accounts.models import Role, User

from .models import Gender, Student

# Urutan = urutan 24 kolom DATA PESERTA DIDIK (dipakai template Excel & tampilan form).
FIELDS = [
    ("full_name", "Nama Peserta Didik"),
    ("nis", "Nomor Induk"),
    ("nisn", "NISN"),
    ("birth_place", "Tempat Lahir"),
    ("birth_date", "Tanggal Lahir"),
    ("gender", "Jenis Kelamin"),
    ("religion", "Agama"),
    ("family_status", "Status dalam Keluarga"),
    ("child_order", "Anak ke"),
    ("address", "Alamat Peserta Didik"),
    ("phone", "Nomor Telepon Rumah"),
    ("previous_school", "Sekolah Asal"),
    ("accepted_grade", "Diterima di Kelas"),
    ("accepted_date", "Diterima pada Tanggal"),
    ("father_name", "Nama Ayah"),
    ("mother_name", "Nama Ibu"),
    ("parent_address", "Alamat Orang Tua"),
    ("parent_phone", "Nomor Telepon Orang Tua"),
    ("father_job", "Pekerjaan Ayah"),
    ("mother_job", "Pekerjaan Ibu"),
    ("guardian_name", "Nama Wali"),
    ("guardian_address", "Alamat Wali"),
    ("guardian_phone", "Nomor Telepon Wali"),
    ("guardian_job", "Pekerjaan Wali"),
]
FIELD_NAMES = [name for name, _ in FIELDS]
LABELS = dict(FIELDS)
DATE_FIELDS = {"birth_date", "accepted_date"}
PHONE_FIELDS = {"phone", "parent_phone", "guardian_phone"}
# Data pribadi: hanya untuk operator & wali kelas (PRD bagian non-fungsional).
PUBLIC_FIELDS = {"full_name", "nis", "nisn", "gender"}

MONTHS = {
    "januari": 1, "februari": 2, "pebruari": 2, "maret": 3, "april": 4, "mei": 5, "juni": 6,
    "juli": 7, "agustus": 8, "september": 9, "oktober": 10, "november": 11, "nopember": 11, "desember": 12,
}  # fmt: skip


def text(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(str(value).split())


def clean_nisn(value):
    """NISN = 10 angka. Excel sering menyimpan NISN sebagai angka sehingga nol di depan hilang
    (0100000132 -> 100000132): angka dari sel numerik dikembalikan ke 10 digit."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(int(value)).zfill(10)
    value = text(value).replace(" ", "").replace("'", "")
    if value and not re.fullmatch(r"\d{10}", value):
        raise ValueError("NISN harus 10 angka.")
    return value


def nis_key(value):
    """Nomor induk untuk dicocokkan: teks LENGKAP tanpa spasi, huruf besar. Bagian sebelum garis miring TIDAK
    unik (data asli: "9924/024.085", "9924/024.088", "9924/025.001" = tiga siswa berbeda)."""
    return re.sub(r"\s+", "", text(value)).upper()


def same_nis(nis):
    """Filter siswa yang nomor induknya sama dengan `nis`."""
    return Q(nis__iexact=nis_key(nis))


def clean_nis(value):
    value = text(value).replace("'", "")
    if len(value) > 30:
        raise ValueError("Nomor induk maksimal 30 karakter.")
    return value


def clean_phone(value):
    """Nomor telepon: boleh +, spasi, titik, tanda hubung; disimpan sebagai angka (+ di depan) 8-15 digit."""
    value = text(value)
    if value in ("", "-"):
        return ""
    plus = value.startswith("+")
    digits = re.sub(r"[\s.\-()]", "", value.lstrip("+"))
    if not digits.isdigit() or not 8 <= len(digits) <= 15:
        raise ValueError("Nomor telepon tidak valid (8-15 angka).")
    return ("+" if plus else "") + digits


def clean_date(value):
    """Tanggal dari sel Excel (datetime), "2009-05-12", "12-05-2009", "12/05/2009", atau "12 Mei 2009"."""
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = text(value)
    if raw in ("", "-"):
        return None
    try:
        if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", raw):
            return date.fromisoformat("-".join(part.zfill(2) for part in raw.split("-")))
        match = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", raw)
        if match:
            day, month, year = map(int, match.groups())
            return date(year, month, day)
        match = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", raw)
        if match and match.group(2).lower() in MONTHS:
            return date(int(match.group(3)), MONTHS[match.group(2).lower()], int(match.group(1)))
    except ValueError:
        pass
    raise ValueError(f"Tanggal tidak valid: {raw}. Gunakan format 12-05-2009 atau 12 Mei 2009.")


def clean_gender(value):
    raw = text(value).upper()
    if not raw:
        return ""
    if raw in ("L", "LK", "LAKI-LAKI", "LAKI LAKI", "LAKI"):
        return Gender.MALE
    if raw in ("P", "PR", "PEREMPUAN", "WANITA"):
        return Gender.FEMALE
    raise ValueError("Jenis kelamin diisi L atau P.")


def clean_child_order(value):
    raw = text(value)
    if raw in ("", "-", "0"):  # 0 = belum diisi di buku induk lama
        return None
    if not raw.isdigit() or not 1 <= int(raw) <= 30:
        raise ValueError("Anak ke- diisi angka.")
    return int(raw)


# Tanda "kosong" yang lazim di buku induk (mis. kolom wali yang tidak diisi).
BLANK_MARKS = ("-", "--", "–", "—")


def clean_field(name, value):
    if text(value) in BLANK_MARKS:
        return ""
    if name == "nisn":
        return clean_nisn(value)
    if name == "nis":
        return clean_nis(value)
    if name in DATE_FIELDS:
        return clean_date(value)
    if name in PHONE_FIELDS:
        return clean_phone(value)
    if name == "gender":
        return clean_gender(value)
    if name == "child_order":
        return clean_child_order(value)
    return text(value)


def duplicates_in_db(school, nisn, nis, exclude_id=None):
    """{"nisn": [nama...], "nis": [nama...]} siswa lain di sekolah ini yang memakai nomor yang sama."""
    found = {}
    others = Student.objects.filter(school=school).exclude(pk=exclude_id)
    if nisn:
        names = list(others.filter(nisn=nisn).values_list("full_name", flat=True))
        if names:
            found["nisn"] = names
    if nis:
        names = list(others.filter(same_nis(nis)).values_list("full_name", flat=True))
        if names:
            found["nis"] = names
    return found


def match_account(school, nis, full_name, taken_ids=()):
    """Akun siswa LMS untuk record buku induk: NIS akun = nomor induk, cadangannya nama yang sama persis
    (hanya jika satu-satunya). Akun yang sudah terhubung ke record lain tidak dipakai."""
    accounts = User.objects.filter(schools=school, role=Role.STUDENT, rpt_student__isnull=True).exclude(
        pk__in=taken_ids
    )
    if nis:
        found = list(accounts.filter(nis__in={nis, nis_key(nis)})[:2])
        if len(found) == 1:
            return found[0]
    if full_name:
        found = list(accounts.filter(Q(full_name__iexact=full_name))[:2])
        if len(found) == 1:
            return found[0]
    return None
