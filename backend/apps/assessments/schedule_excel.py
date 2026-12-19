"""Template & impor Excel Jadwal Ujian (panitia/admin).

Template berisi SEMUA asesmen sekolah aktif (urut kelas, mapel) dengan isian saat ini: jadwal (tanggal, jam
mulai & selesai, durasi, terbit) dan seluruh isian form "Info Asesmen" (judul, petunjuk, KKM, remedial,
kunci jawaban, kumpul otomatis, layar penuh, acak, kunci perangkat, kartu ujian, guru pengawas).
Isian berupa daftar pilihan (dropdown) sebisa mungkin.

Aturan impor:
- baris dicocokkan lewat kolom ID; sel kosong = tidak diubah; hanya baris yang berubah/salah ditampilkan;
- Tanggal, Jam Mulai, Jam Selesai diisi bersama (dibuka & tenggat di hari yang sama);
- setiap baris diperiksa `AssessmentSerializer` (aturan SAMA dengan form Info Asesmen: KKM-remedial, aturan
  jadwal sekolah, syarat terbit, kartu ujian, pengawas);
- asesmen yang diubah lewat file ini terkunci bagi guru (`scheduled_by`), sama dengan tombol Terapkan;
- semua atau tidak sama sekali.
"""

import io
import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from rest_framework.exceptions import ValidationError

from apps.common.excel import Column, fill_data_sheet, normalize, open_workbook, sheet_rows
from apps.exams.models import ExamEvent

from .serializers import AssessmentSerializer, proctor_options
from .sharing import event_covers

SHEET = "Jadwal"
MAX_ROWS = 2000
YES, NO = "Ya", "Tidak"
NO_LIMIT = "Tanpa batas"
NO_KKM = "Tanpa KKM"
NO_AUTO_SUBMIT = "Tidak"
FOLLOW_DUE = "Sama dengan tenggat utama"
REMEDIAL_NOW = "Langsung setelah nilai keluar"
NO_EVENT = "Tanpa kartu ujian"
CLEAR = "-"
NO_PROCTOR = "Tanpa pengawas"
PROCTOR_SLOTS = 4  # Pengawas 1..4 (satu dropdown per guru; lebih dari itu atur di form)
PROCTOR_KEYS = tuple(f"proctor{n}" for n in range(1, PROCTOR_SLOTS + 1))

DAYS = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Ahad"]
DATE_CHOICES_DAYS = 120  # pilihan tanggal: hari ini s.d. 120 hari ke depan
TIME_CHOICES = [f"{minutes // 60:02d}:{minutes % 60:02d}" for minutes in range(6 * 60, 18 * 60 + 1, 5)]
REMEDIAL_TIME_CHOICES = TIME_CHOICES + ["23:59"]
DURATION_CHOICES = [NO_LIMIT, 15, 20, 30, 40, 45, 60, 75, 80, 90, 100, 105, 120, 135, 150, 180, 210, 240]
KKM_CHOICES = [NO_KKM, 50, 55, 60, 65, 70, 72, 75, 76, 78, 80, 85, 90]
VIOLATION_CHOICES = [NO_AUTO_SUBMIT, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 20]

INFO_FILL = PatternFill("solid", fgColor="F1F5F9")
# Kelompok isian: jadwal = oranye, info & pengaturan = biru.
GROUP_FILLS = {
    "jadwal": (PatternFill("solid", fgColor="F59E0B"), PatternFill("solid", fgColor="FEF3C7")),
    "info": (PatternFill("solid", fgColor="0284C7"), PatternFill("solid", fgColor="E0F2FE")),
}

COLUMNS = [
    Column("id", "ID", required=True, width=7),
    Column("classroom", "Kelas", width=13),
    Column("subject", "Mapel", width=24),
    Column("status", "Status", width=8),
    Column("questions", "Soal", width=7),
    # --- jadwal ---
    Column("date", "Tanggal Ujian", width=19, text=True),
    Column("start", "Jam Mulai", width=11, text=True),
    Column("end", "Jam Selesai", width=12, text=True),
    Column("duration", "Durasi (menit)", width=14),
    Column("publish", "Terbitkan", width=11),
    # --- info & pengaturan (sama dengan form Info Asesmen) ---
    Column("title", "Judul Asesmen", width=44),
    Column("instructions", "Petunjuk", width=40),
    Column("kkm", "KKM", width=11),
    Column("remedial", "Kesempatan Remedial", width=12),
    Column("remedial_date", "Tanggal Tenggat Remedial", width=24, text=True),
    Column("remedial_time", "Jam Tenggat Remedial", width=12, text=True),
    Column("remedial_open_date", "Tanggal Remedial Dibuka", width=24, text=True),
    Column("remedial_open_time", "Jam Remedial Dibuka", width=12, text=True),
    Column("show_answers", "Tampilkan Kunci Setelah Tenggat", width=15),
    Column("max_violations", "Kumpul Otomatis Setelah Keluar (kali)", width=16),
    Column("fullscreen", "Wajib Layar Penuh", width=12),
    Column("shuffle_questions", "Acak Urutan Soal", width=12),
    Column("shuffle_choices", "Acak Pilihan PG", width=12),
    Column("lock_device", "Kunci Satu Perangkat", width=12),
    Column("exam_event", "Kartu Ujian (Acara)", width=30),
    Column("proctor1", "Pengawas 1", width=30),
    Column("proctor2", "Pengawas 2", width=30),
    Column("proctor3", "Pengawas 3", width=30),
    Column("proctor4", "Pengawas 4", width=30),
    # Hanya keterangan (jadwal yang tersimpan sekarang); sengaja paling kanan agar tidak dikira isian.
    Column("current", "Jadwal Lama (keterangan)", width=36),
]
SCHEDULE_KEYS = ("date", "start", "end", "duration", "publish")
INFO_INPUT_KEYS = (
    "title",
    "instructions",
    "kkm",
    "remedial",
    "remedial_date",
    "remedial_time",
    "remedial_open_date",
    "remedial_open_time",
    "show_answers",
    "max_violations",
    "fullscreen",
    "shuffle_questions",
    "shuffle_choices",
    "lock_device",
    "exam_event",
    *PROCTOR_KEYS,
)
# Kolom Ya/Tidak -> field model.
BOOLEAN_FIELDS = {
    "show_answers": "show_answers",
    "fullscreen": "require_fullscreen",
    "shuffle_questions": "shuffle_questions",
    "shuffle_choices": "shuffle_choices",
    "lock_device": "lock_device",
}
# Nama field serializer -> judul kolom (untuk pesan error).
FIELD_LABELS = {
    "opens_at": "Jam Mulai",
    "due_at": "Jam Selesai",
    "duration_minutes": "Durasi",
    "is_published": "Terbitkan",
    "title": "Judul",
    "instructions": "Petunjuk",
    "passing_score": "KKM",
    "remedial_attempts": "Kesempatan Remedial",
    "remedial_due_at": "Tenggat Remedial",
    "remedial_opens_at": "Remedial Dibuka",
    "show_answers": "Tampilkan Kunci",
    "max_violations": "Kumpul Otomatis",
    "require_fullscreen": "Wajib Layar Penuh",
    "shuffle_questions": "Acak Urutan Soal",
    "shuffle_choices": "Acak Pilihan PG",
    "lock_device": "Kunci Satu Perangkat",
    "exam_event": "Kartu Ujian",
    "proctors": "Guru Pengawas",
}


def date_label(day):
    """Teks tanggal di template, mis. 'Rabu, 16/12/2026' (nama hari membantu panitia memilih)."""
    return f"{DAYS[day.weekday()]}, {day:%d/%m/%Y}"


def teacher_label(teacher):
    """Pilihan guru di dropdown pengawas: 'Nama (username)' agar nama kembar tetap bisa dibedakan."""
    return f"{teacher.full_name} ({teacher.username})"


def event_label(event):
    return f"{event.name} ({event.academic_year}) #{event.id}"


@dataclass
class Lookups:
    """Data pendukung template & impor: acara ujian dan guru pengawas sekolah."""

    events: list
    teachers: list

    @classmethod
    def load(cls, school):
        events = ExamEvent.objects.filter(school=school).order_by("-academic_year", "name")
        return cls(events=list(events), teachers=list(proctor_options(school)))


def template_columns(lookups):
    """Kolom template dengan dropdown. Dropdown bergaya peringatan, jadi nilai lain (mis. jam 05:45)
    tetap boleh diketik."""
    today = timezone.localdate()
    dates = [date_label(today + timedelta(days=n)) for n in range(DATE_CHOICES_DAYS + 1)]
    yes_no = [YES, NO]
    choices = {
        "date": dates,
        "start": TIME_CHOICES,
        "end": TIME_CHOICES,
        "duration": DURATION_CHOICES,
        "publish": yes_no,
        "kkm": KKM_CHOICES,
        "remedial": [0, 1, 2, 3],
        "remedial_date": [FOLLOW_DUE] + dates,
        "remedial_time": REMEDIAL_TIME_CHOICES,
        "remedial_open_date": [REMEDIAL_NOW] + dates,
        "remedial_open_time": TIME_CHOICES,
        "max_violations": VIOLATION_CHOICES,
        "exam_event": [NO_EVENT] + [event_label(e) for e in lookups.events],
        **{key: [NO_PROCTOR] + [teacher_label(t) for t in lookups.teachers] for key in PROCTOR_KEYS},
        **{key: yes_no for key in BOOLEAN_FIELDS},
    }
    result = []
    for column in COLUMNS:
        if column.key in choices:
            column = Column(
                column.key, column.label, column.required, column.width, column.text, choices[column.key]
            )
        result.append(column)
    return result


def school_assessments(user, school):
    """Semua asesmen sekolah (Jadwal Ujian = panitia, lihat exams/committee.py)."""
    from .views import school_assessments as all_of_school  # hindari impor melingkar

    return (
        all_of_school(school)
        .select_related(
            "teaching_assignment__classroom__school", "teaching_assignment__subject", "exam_event"
        )
        .prefetch_related("questions", "proctors")
        .order_by("teaching_assignment__classroom__grade", "teaching_assignment__classroom__name", "title")
    )


def _local(value):
    return timezone.localtime(value) if value else None


def _current_text(a):
    opens, due = _local(a.opens_at), _local(a.due_at)
    first = f"Dibuka {opens:%d/%m/%Y %H.%M}" if opens else "Langsung saat terbit"
    return f"{first} · tenggat {due:%d/%m/%Y %H.%M}"


def _yes_no(value):
    return YES if value else NO


def current_values(a):
    """Isian template untuk satu asesmen = keadaan sekarang (diunggah ulang tanpa diubah = tidak berubah)."""
    opens, due, remedial_due = _local(a.opens_at), _local(a.due_at), _local(a.remedial_due_at)
    remedial_opens = _local(a.remedial_opens_at)
    values = {
        "id": a.id,
        "classroom": a.teaching_assignment.classroom.name,
        "subject": a.teaching_assignment.subject.name,
        "status": "Terbit" if a.is_published else "Draf",
        "questions": len(a.questions.all()),
        "current": _current_text(a),
        "duration": a.duration_minutes or NO_LIMIT,
        "publish": _yes_no(a.is_published),
        "title": a.title,
        "instructions": a.instructions,
        "kkm": a.passing_score if a.passing_score is not None else NO_KKM,
        "remedial": a.remedial_attempts,
        "remedial_date": date_label(remedial_due.date()) if remedial_due else FOLLOW_DUE,
        "remedial_time": f"{remedial_due:%H:%M}" if remedial_due else None,
        "remedial_open_date": date_label(remedial_opens.date()) if remedial_opens else REMEDIAL_NOW,
        "remedial_open_time": f"{remedial_opens:%H:%M}" if remedial_opens else None,
        "max_violations": a.max_violations or NO_AUTO_SUBMIT,
        "exam_event": event_label(a.exam_event) if a.exam_event else NO_EVENT,
    }
    proctors = list(a.proctors.all())
    for index, key in enumerate(PROCTOR_KEYS):
        values[key] = teacher_label(proctors[index]) if index < len(proctors) else None
    if not proctors:
        values["proctor1"] = NO_PROCTOR
    for key, field in BOOLEAN_FIELDS.items():
        values[key] = _yes_no(getattr(a, field))
    # Jadwal satu hari diisi ulang apa adanya; jadwal lama (lintas hari / tanpa jam buka) dikosongkan.
    if opens and opens.date() == due.date():
        values.update(date=date_label(opens.date()), start=f"{opens:%H:%M}", end=f"{due:%H:%M}")
    return values


GUIDE = [
    "Jadwal & Pengaturan Ujian (SAS) — diisi panitia/admin",
    "",
    f"Isi di lembar '{SHEET}'. Setiap baris = satu asesmen di satu kelas. Semua kolom sudah berisi pengaturan",
    "   saat ini; ubah yang perlu saja. Kolom abu-abu (ID, Kelas, Mapel, Status, Soal, Jadwal Lama) hanya keterangan.",
    "Kolom bertanda ▼: klik sel, lalu klik tanda panah kecil di kanannya untuk MEMILIH dari daftar.",
    "",
    "JADWAL (judul oranye)",
    "Tanggal Ujian, Jam Mulai, Jam Selesai: diisi bersamaan. Jam Mulai = paling awal siswa boleh menekan Mulai;",
    "   Jam Selesai = batas akhir di hari yang sama (yang masih mengerjakan berhenti otomatis).",
    "Durasi (menit): lama mengerjakan per siswa (5-300), atau 'Tanpa batas'.",
    "Terbitkan: Ya = terlihat siswa (mulai sesuai jadwal), Tidak = draf. Asesmen tanpa soal/kunci tidak bisa terbit.",
    "",
    "INFO & PENGATURAN (judul biru) — sama dengan form Info Asesmen guru",
    "Judul Asesmen & Petunjuk: teks bebas. Isi Petunjuk dengan '-' untuk mengosongkannya.",
    "KKM: nilai ketuntasan (skala 100) atau 'Tanpa KKM'. Remedial butuh KKM.",
    "Kesempatan Remedial: 0-3 kali untuk siswa di bawah KKM.",
    "Tanggal & Jam Tenggat Remedial: batas remedial (setelah tenggat utama), atau 'Sama dengan tenggat utama'.",
    "Tanggal & Jam Remedial Dibuka: siswa di bawah KKM baru bisa remedial sejak waktu ini (mis. hari remedial),"
    " atau 'Langsung setelah nilai keluar'.",
    "Tampilkan Kunci Setelah Tenggat: Ya = siswa melihat kunci jawaban setelah tenggat (remedial) lewat.",
    "Kumpul Otomatis Setelah Keluar: jawaban otomatis dikumpulkan setelah siswa keluar halaman ujian sebanyak",
    "   itu (pindah tab/aplikasi), atau 'Tidak' = hanya dicatat.",
    "Wajib Layar Penuh, Acak Urutan Soal, Acak Pilihan PG, Kunci Satu Perangkat: Ya / Tidak.",
    "Kartu Ujian (Acara): siswa wajib layak & memasukkan token kartu ujian acara itu, atau 'Tanpa kartu ujian'.",
    f"Pengawas 1-{PROCTOR_SLOTS}: pilih guru dari daftar, satu guru per kolom. Kolom yang tidak dipakai biarkan kosong.",
    "   Pilih 'Tanpa pengawas' di Pengawas 1 (kolom lain kosong) untuk menghapus semua pengawas.",
    "",
    "Jangan mengubah kolom ID dan jangan menambah baris baru. Sel kosong = tidak diubah.",
    "Mengisi banyak baris sekaligus: isi satu sel, Ctrl+C, blok sel di bawahnya, Ctrl+V.",
    "Asesmen yang diubah lewat file ini terkunci bagi guru (info hanya bisa dilihat), sama seperti tombol",
    "   Terapkan di halaman Jadwal Ujian. Jika ada satu baris salah, tidak ada yang disimpan.",
]
GUIDE_HEADINGS = (GUIDE[0], "JADWAL (judul oranye)", GUIDE[12])


def build_template(user, school):
    assessments = list(school_assessments(user, school))
    lookups = Lookups.load(school)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = SHEET
    columns = template_columns(lookups)
    fill_data_sheet(workbook, sheet, columns, max_rows=max(len(assessments), 1) + 50)
    groups = {key: "jadwal" for key in SCHEDULE_KEYS} | {key: "info" for key in INFO_INPUT_KEYS}
    for index, column in enumerate(columns, start=1):
        if column.key in groups:  # kolom isian: judul berwarna + tanda ▼ jika ada daftar pilihan
            header = sheet.cell(row=1, column=index)
            header.value = f"{column.label} ▼" if column.choices else column.label
            header.fill = GROUP_FILLS[groups[column.key]][0]
    sheet.row_dimensions[1].height = 45
    for row, a in enumerate(assessments, start=2):
        values = current_values(a)
        for index, column in enumerate(columns, start=1):
            cell = sheet.cell(row=row, column=index, value=values.get(column.key))
            group = groups.get(column.key)
            cell.fill = GROUP_FILLS[group][1] if group else INFO_FILL
    sheet.freeze_panes = "F2"  # ID, Kelas, Mapel, Status, Soal tetap terlihat saat digeser ke kanan

    guide = workbook.create_sheet("Petunjuk", 0)
    for row, text in enumerate(GUIDE, start=1):
        guide.cell(row=row, column=1, value=text).font = Font(
            bold=text in GUIDE_HEADINGS, size=13 if row == 1 else 11
        )
    guide.column_dimensions["A"].width = 115
    workbook.active = workbook.index(sheet)
    sheet.sheet_view.tabSelected = True
    guide.sheet_view.tabSelected = False

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def parse_date(text):
    """'Rabu, 16/12/2026' (pilihan dropdown), '16/12/2026', '16-12-2026', '2026-12-16' (atau tanggal
    Excel '2026-12-16 00:00:00') -> date. Nama hari diabaikan."""
    iso = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    local = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", text)
    try:
        if iso:
            return datetime(int(iso.group(1)), int(iso.group(2)), int(iso.group(3))).date()
        if local:
            year = int(local.group(3))
            year = year + 2000 if year < 100 else year
            return datetime(year, int(local.group(2)), int(local.group(1))).date()
    except ValueError:
        pass
    raise ValueError(f"Tanggal '{text}' tidak dikenali (pilih dari daftar, mis. Rabu, 16/12/2026).")


def parse_time(text, label):
    """'07:30', '7.30', '07:30:00', '730' -> time."""
    match = re.fullmatch(r"(\d{1,2})[:.]?(\d{2})(?:[:.]\d{2})?", text.strip())
    if match:
        hour, minute = int(match.group(1)), int(match.group(2))
        if hour < 24 and minute < 60:
            return time(hour, minute)
    raise ValueError(f"{label} '{text}' tidak dikenali (contoh: 07:30).")


def _aware(day, moment):
    return timezone.make_aware(datetime.combine(day, moment), timezone.get_current_timezone())


def _number(text, label, low, high, none_words=()):
    if normalize(text) in {normalize(word) for word in none_words}:
        return None
    try:
        number = int(float(text.replace(",", ".")))
    except ValueError:
        raise ValueError(f"{label} harus angka {low}-{high}.") from None
    if not low <= number <= high:
        raise ValueError(f"{label} harus angka {low}-{high}.")
    return number


def _yes_no_value(text, label):
    word = normalize(text)
    if word in ("ya", "y", "terbit", "terbitkan", "1", "true"):
        return True
    if word in ("tidak", "t", "draf", "draft", "0", "false"):
        return False
    raise ValueError(f"{label} diisi Ya atau Tidak, bukan '{text}'.")


def teacher_from(text, teachers):
    """Isi satu kolom Pengawas -> guru (None = 'Tanpa pengawas'). Dicocokkan pilihan 'Nama (username)',
    username, atau nama lengkap (huruf besar diabaikan)."""
    key = normalize(text)
    if key in (normalize(NO_PROCTOR), CLEAR):
        return None
    matches = [t for t in teachers if normalize(teacher_label(t)) == key or normalize(t.username) == key]
    matches = matches or [t for t in teachers if normalize(t.full_name) == key]
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise ValueError(f"Pengawas: nama '{text}' dimiliki lebih dari satu guru, pilih dari daftar.")
    raise ValueError(f"Pengawas: guru '{text}' tidak ditemukan di sekolah ini (pilih dari daftar).")


def _find_event(text, assessment, events):
    if normalize(text) in (normalize(NO_EVENT), CLEAR):
        return None
    match = re.search(r"#(\d+)\s*$", text)
    event = next((e for e in events if match and e.id == int(match.group(1))), None)
    event = event or next((e for e in events if normalize(e.name) == normalize(text)), None)
    if event is None:
        raise ValueError(f"Kartu Ujian: acara '{text}' tidak ditemukan (pilih dari daftar).")
    classroom = assessment.teaching_assignment.classroom
    if not event_covers(event, classroom):
        raise ValueError(f"Kartu Ujian: kelas {classroom.name} tidak ikut acara {event.name}.")
    return event


def _remedial_due(data):
    if normalize(data["remedial_date"]) in (normalize(FOLLOW_DUE), CLEAR):
        return None
    if not data["remedial_time"]:
        raise ValueError("Isi Jam Tenggat Remedial (atau pilih 'Sama dengan tenggat utama').")
    day = parse_date(data["remedial_date"])
    return _aware(day, parse_time(data["remedial_time"], "Jam Tenggat Remedial"))


def _remedial_opens(data):
    if normalize(data["remedial_open_date"]) in (normalize(REMEDIAL_NOW), CLEAR):
        return None
    if not data["remedial_open_time"]:
        raise ValueError("Isi Jam Remedial Dibuka (atau pilih 'Langsung setelah nilai keluar').")
    day = parse_date(data["remedial_open_date"])
    return _aware(day, parse_time(data["remedial_open_time"], "Jam Remedial Dibuka"))


class RowReader:
    """Isian satu baris -> attrs yang BERUBAH (untuk serializer), teks perubahan, dan error."""

    def __init__(self, data, assessment, lookups, now):
        self.data, self.assessment, self.lookups, self.now = data, assessment, lookups, now
        self.attrs, self.changes, self.errors = {}, [], []

    def field(self, key, field, convert, describe, compare=None, to_data=None):
        """Baca satu kolom; sel kosong = tidak diubah."""
        if not self.data[key]:
            return
        try:
            value = convert(self.data[key])
        except ValueError as error:
            self.errors.append(str(error))
            return
        current = getattr(self.assessment, field)
        if (compare or (lambda v: v))(value) != (compare or (lambda v: v))(current):
            self.attrs[field] = to_data(value) if to_data else value
            self.changes.append(describe(value))

    def schedule(self):
        filled = [self.data["date"], self.data["start"], self.data["end"]]
        if not any(filled):
            return
        if not all(filled):
            self.errors.append(
                "Isi Tanggal Ujian, Jam Mulai, dan Jam Selesai bersamaan (atau kosongkan ketiganya)."
            )
            return
        try:
            day = parse_date(self.data["date"])
            opens = _aware(day, parse_time(self.data["start"], "Jam Mulai"))
            due = _aware(day, parse_time(self.data["end"], "Jam Selesai"))
        except ValueError as error:
            self.errors.append(str(error))
            return
        if (opens, due) == (self.assessment.opens_at, self.assessment.due_at):
            return
        if due <= opens:
            self.errors.append("Jam Selesai harus setelah Jam Mulai.")
        elif due <= self.now:
            self.errors.append("Jam Selesai sudah lewat. Isi jadwal yang akan datang.")
        else:
            self.attrs.update(opens_at=opens.isoformat(), due_at=due.isoformat())
            self.changes.append(f"Jadwal: {_local(opens):%d/%m/%Y %H.%M}–{_local(due):%H.%M}")

    def read(self):
        a, lookups = self.assessment, self.lookups
        self.schedule()
        self.field(
            "duration",
            "duration_minutes",
            lambda t: _number(t, "Durasi", 5, 300, [NO_LIMIT, "tanpa", CLEAR]),
            lambda v: f"Durasi: {v} menit" if v else "Durasi: tanpa batas",
        )
        self.field(
            "publish",
            "is_published",
            lambda t: _yes_no_value(t, "Terbitkan"),
            lambda v: "Terbitkan" if v else "Jadikan draf",
        )
        self.field("title", "title", str.strip, lambda v: f"Judul: {v}")
        self.field(
            "instructions",
            "instructions",
            lambda t: "" if t.strip() == CLEAR else t.strip(),
            lambda v: "Petunjuk diubah" if v else "Petunjuk dikosongkan",
            compare=str.strip,
        )
        self.field(
            "kkm",
            "passing_score",
            lambda t: _number(t, "KKM", 0, 100, [NO_KKM, "tanpa", CLEAR]),
            lambda v: f"KKM: {v}" if v is not None else "Tanpa KKM",
        )
        self.field(
            "remedial",
            "remedial_attempts",
            lambda t: _number(t, "Kesempatan Remedial", 0, 3),
            lambda v: f"Remedial: {v} kali",
        )
        self.field(
            "max_violations",
            "max_violations",
            lambda t: _number(t, "Kumpul Otomatis", 0, 20, [NO_AUTO_SUBMIT, CLEAR]) or 0,
            lambda v: f"Kumpul otomatis setelah keluar {v} kali" if v else "Tanpa kumpul otomatis",
        )
        for key, field in BOOLEAN_FIELDS.items():
            label = FIELD_LABELS[field]
            self.field(
                key,
                field,
                lambda t, label=label: _yes_no_value(t, label),
                lambda v, label=label: f"{label}: {_yes_no(v)}",
            )
        if self.data["remedial_date"]:
            self.field(
                "remedial_date",
                "remedial_due_at",
                lambda t: _remedial_due(self.data),
                lambda v: (
                    f"Tenggat remedial: {_local(v):%d/%m/%Y %H.%M}" if v else "Tenggat remedial = utama"
                ),
                to_data=lambda v: v.isoformat() if v else None,
            )
        elif self.data["remedial_time"]:
            self.errors.append("Isi Tanggal Tenggat Remedial bersama jamnya.")
        if self.data["remedial_open_date"]:
            self.field(
                "remedial_open_date",
                "remedial_opens_at",
                lambda t: _remedial_opens(self.data),
                lambda v: (
                    f"Remedial dibuka: {_local(v):%d/%m/%Y %H.%M}"
                    if v
                    else "Remedial langsung setelah nilai keluar"
                ),
                to_data=lambda v: v.isoformat() if v else None,
            )
        elif self.data["remedial_open_time"]:
            self.errors.append("Isi Tanggal Remedial Dibuka bersama jamnya.")
        self.field(
            "exam_event",
            "exam_event",
            lambda t: _find_event(t, a, lookups.events),
            lambda v: f"Kartu ujian: {v.name}" if v else "Tanpa kartu ujian",
            to_data=lambda v: v.id if v else None,
        )
        cells = [self.data[key] for key in PROCTOR_KEYS if self.data[key]]
        if cells:
            chosen = []
            try:
                for cell in cells:
                    teacher = teacher_from(cell, lookups.teachers)
                    if teacher and teacher not in chosen:
                        chosen.append(teacher)
            except ValueError as error:
                self.errors.append(str(error))
            else:
                current = [t.id for t in a.proctors.all()]
                # Lebih dari 4 pengawas (diatur di form): kolom yang tidak diubah = tetap semuanya.
                unchanged = {t.id for t in chosen} in (set(current), set(current[:PROCTOR_SLOTS]))
                if not unchanged:
                    self.attrs["proctors"] = [t.id for t in chosen]
                    names = ", ".join(t.full_name for t in chosen)
                    self.changes.append(f"Pengawas: {names}" if chosen else "Pengawas dikosongkan")
        return self


def serializer_errors(detail):
    """Error AssessmentSerializer -> kalimat dengan nama kolom."""
    if not isinstance(detail, dict):
        return [str(text) for text in (detail if isinstance(detail, list) else [detail])]
    messages = []
    for field, value in detail.items():
        label = FIELD_LABELS.get(field)
        for text in value if isinstance(value, list) else [value]:
            messages.append(f"{label}: {text}" if label else str(text))
    return messages


def parse(request, school, file):
    """Baca file. Mengembalikan (rows, records); rows hanya baris yang berubah atau salah."""
    workbook = open_workbook(file)
    sheet = workbook[SHEET] if SHEET in workbook.sheetnames else workbook.active
    data_rows = sheet_rows(sheet, COLUMNS, MAX_ROWS)
    workbook.close()
    if not data_rows:
        raise ValidationError({"file": f"Tidak ada data di lembar '{SHEET}'."})

    by_id = {str(a.id): a for a in school_assessments(request.user, school)}
    lookups = Lookups.load(school)
    now = timezone.now()
    rows, records, seen = [], [], set()
    for item in data_rows:
        data = item["data"]
        assessment = by_id.get(data["id"].removesuffix(".0"))
        row = {"row": item["row"], "classroom": data["classroom"], "title": data["title"], "changes": ""}
        if assessment is None:
            row["errors"] = ["Asesmen tidak ditemukan di sekolah ini (periksa kolom ID)."]
            rows.append(row)
            continue
        row.update(classroom=assessment.teaching_assignment.classroom.name, title=assessment.title)
        if assessment.id in seen:
            row["errors"] = ["Asesmen ini muncul lebih dari sekali di file."]
            rows.append(row)
            continue
        seen.add(assessment.id)

        reader = RowReader(data, assessment, lookups, now).read()
        errors = reader.errors
        if not reader.changes and not errors:
            continue  # tidak berubah
        serializer = None
        if not errors:
            # Aturan sama dengan form Info Asesmen (KKM-remedial, jadwal sekolah, syarat terbit, kartu ujian).
            serializer = AssessmentSerializer(
                assessment, data=reader.attrs, partial=True, context={"request": request}
            )
            if not serializer.is_valid():
                errors = serializer_errors(serializer.errors)
        row.update(changes=", ".join(reader.changes), errors=errors)
        rows.append(row)
        if not errors:
            records.append({"serializer": serializer, "lock": set(reader.attrs) != {"is_published"}})
    if not rows:
        raise ValidationError({"file": "Tidak ada perubahan di file ini."})
    return rows, records


def save(records, user):
    """Simpan semua baris (dipanggil hanya jika semua baris benar)."""
    with transaction.atomic():
        for record in records:
            assessment = record["serializer"].save()
            if record["lock"] and assessment.scheduled_by_id != user.id:
                # Diatur panitia: terkunci bagi guru, sama dengan tombol Terapkan.
                assessment.scheduled_by = user
                assessment.save(update_fields=["scheduled_by"])
    return len(records)
