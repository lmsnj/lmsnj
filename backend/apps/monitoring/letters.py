"""Surat teguran Kepala Sekolah kepada guru (Monitoring Tahap 8b).

- Hanya Kepala Sekolah (jabatan aktif di LeadershipAccess) yang boleh menerbitkan; fitur
  `monitoring` harus menyala.
- Isi surat disusun otomatis dari data Monitoring (`draft_letter`), lalu boleh diedit sebelum terbit.
- Nomor surat urut per sekolah per tahun mengikuti format di Kop Surat.
- Setelah terbit isi tidak bisa diubah; kop & penanda tangan disalin agar surat lama tetap sama.
"""

import re

from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.school_settings.services import feature_enabled
from apps.schools.serializers import school_logo_url

from . import services
from .models import (
    DEFAULT_NUMBER_FORMAT,
    LeadershipAccess,
    Letterhead,
    LetterLevel,
    LetterStatus,
    Position,
    TeacherContact,
    WarningLetter,
)

ROMAN_MONTHS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
MONTHS = [
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]


def indonesian_date(day):
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


# --- Siapa boleh menerbitkan ---


def headmaster_access(user, school):
    """Jabatan Kepala Sekolah aktif milik user di sekolah ini (atau None)."""
    if school is None or not user.is_authenticated:
        return None
    return LeadershipAccess.objects.filter(
        school=school, user=user, position=Position.HEADMASTER, is_active=True
    ).first()


def can_issue(user, school):
    return (
        school is not None and feature_enabled(school, "monitoring") and bool(headmaster_access(user, school))
    )


# --- Kop & nomor ---


def letterhead_data(school):
    """Isi kop yang dipakai saat ini (Identitas Sekolah + Kop Surat)."""
    head = Letterhead.objects.filter(school=school).first() or Letterhead(school=school)
    return {
        "school_name": school.name,
        "official_name": head.official_name or school.name,
        "slogan": school.slogan,
        "logo_url": school_logo_url(school),
        "foundation": head.foundation,
        "tagline": head.tagline,
        "region": head.region,
        "address": head.address,
        "phone": head.phone,
        "fax": head.fax,
        "email": head.email,
        "website": head.website,
        "npsn": head.npsn,
        "city": head.city,
        "greeting_open": head.greeting_open,
        "greeting_close": head.greeting_close,
    }


def format_number(template, sequence, day, school_code):
    template = template or DEFAULT_NUMBER_FORMAT
    return (
        template.replace("{no}", f"{sequence:03d}")
        .replace("{bulan}", ROMAN_MONTHS[day.month - 1])
        .replace("{tahun}", str(day.year))
        .replace("{kode}", school_code.upper())
    )


def next_sequence(school, year):
    last = WarningLetter.objects.filter(school=school, year=year).aggregate(m=Max("sequence"))["m"]
    return (last or 0) + 1


def preview_number(school, day=None):
    day = day or timezone.localdate()
    head = Letterhead.objects.filter(school=school).first()
    template = head.number_format if head else DEFAULT_NUMBER_FORMAT
    return format_number(template, next_sequence(school, day.year), day, school.code)


# --- Nomor WhatsApp ---


def normalize_whatsapp(text):
    """Nomor WA dalam format internasional tanpa '+', mis. 0812-3456 -> 628123456. Kosong = ''."""
    digits = re.sub(r"\D", "", text or "")
    if not digits:
        return ""
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    elif digits.startswith("8"):
        digits = "62" + digits
    if not 9 <= len(digits) <= 15:
        raise ValidationError({"whatsapp": "Nomor WhatsApp tidak valid. Contoh: 081234567890."})
    return digits


def whatsapp_of(user):
    contact = TeacherContact.objects.filter(user=user).first()
    return contact.whatsapp if contact else ""


# --- Isi surat ---


def previous_letters(school, teacher):
    return WarningLetter.objects.filter(school=school, teacher=teacher, status=LetterStatus.SENT)


def suggested_level(school, teacher):
    count = previous_letters(school, teacher).count()
    return min(count + 1, LetterLevel.THIRD)


def _percent(value):
    return "-" if value is None else f"{value:g}%"


def findings(row, missing_count):
    """Daftar temuan (kalimat) dari baris progres guru."""
    items = []
    jp = row.get("jp") or {}
    if jp.get("scheduled"):
        items.append(
            f"JP terlaksana {jp['recorded']} dari {jp['scheduled']} JP terjadwal ({_percent(jp['rate'])})."
        )
    if row["meetings_scheduled"]:
        items.append(
            f"Presensi pertemuan diisi {row['meetings_recorded']} dari {row['meetings_scheduled']} pertemuan"
            + (f"; {missing_count} pertemuan belum diisi presensinya." if missing_count else ".")
        )
    for item in row["indicators"]:
        if item["code"] in ("presensi", "jp") or item["rate"] is None or item["rate"] >= 100:
            continue
        items.append(f"{item['label']}: capaian {_percent(item['rate'])} dari target.")
    if row["score"] is not None:
        items.append(f"Skor keaktifan pembelajaran {row['score']:g} (status {row['status']}).")
    return items


def draft_letter(school, teacher, period):
    """Rancangan surat: {level, subject, body, number, snapshot, ...} (belum disimpan)."""
    progress = services.teacher_progress(school, period, {"teacher": teacher.pk})
    row = next((r for r in progress["teachers"] if r["id"] == teacher.pk), None)
    if row is None:
        raise ValidationError({"teacher": "Guru ini tidak mengampu kelas di tahun ajaran aktif."})
    assignments = services.scoped_assignments(school, {"teacher": teacher.pk})
    meetings = services.meeting_stats(school, assignments, period["date_from"], period["date_to"])
    level = suggested_level(school, teacher)
    label = LetterLevel(level).label
    points = findings(row, len(meetings["missing"]))
    previous = previous_letters(school, teacher).order_by("-issued_on").first()

    head = Letterhead.objects.filter(school=school).first() or Letterhead(school=school)
    lines = []
    if head.greeting_open:
        # Pembuka khas pesantren, menyertai salam pembuka di kop surat.
        lines += [
            "Salam silaturahim kami sampaikan, semoga Bapak/Ibu senantiasa dalam lindungan Allah SWT, "
            "sehingga dapat melaksanakan aktivitas dengan baik.",
            "",
        ]
    lines += [
        f"Berdasarkan hasil monitoring pelaksanaan pembelajaran pada periode "
        f"{indonesian_date(period['date_from'])} sampai dengan {indonesian_date(period['date_to'])}, "
        "kami mencatat hal-hal berikut terkait pelaksanaan tugas Bapak/Ibu:",
        "",
        *[f"{index}. {point}" for index, point in enumerate(points, start=1)],
        "",
    ]
    if previous:
        lines += [
            f"Hal ini merupakan tindak lanjut dari surat {previous.get_level_display()} "
            f"Nomor {previous.number} tanggal {indonesian_date(previous.issued_on)}.",
            "",
        ]
    lines += [
        f"Sehubungan dengan hal tersebut, melalui surat ini kami menyampaikan {label} dan meminta "
        "Bapak/Ibu untuk segera melengkapi presensi, melaksanakan jam pelajaran sesuai jadwal, serta "
        "memenuhi kewajiban pembelajaran di LMS.",
        "",
        "Demikian surat teguran ini kami sampaikan untuk diperhatikan dan dilaksanakan. "
        "Atas perhatian dan kerja sama Bapak/Ibu, kami ucapkan terima kasih.",
    ]
    snapshot = {
        "score": row["score"],
        "status": row["status"],
        "jp": row["jp"],
        "meetings_scheduled": row["meetings_scheduled"],
        "meetings_recorded": row["meetings_recorded"],
        "missing_attendance": len(meetings["missing"]),
        "indicators": row["indicators"],
    }
    return {
        "teacher": teacher.pk,
        "teacher_name": teacher.full_name,
        "teacher_nip": teacher.nip,
        "whatsapp": whatsapp_of(teacher),
        "level": level,
        "subject": f"Surat {label}",
        "body": "\n".join(lines),
        "number": preview_number(school),
        "period_from": period["date_from"],
        "period_to": period["date_to"],
        "snapshot": snapshot,
        "previous_count": previous_letters(school, teacher).count(),
    }


# --- Terbitkan & batalkan ---


def issue_letter(school, issuer, teacher, data):
    """Simpan surat baru dengan nomor urut berikutnya. `data` sudah diperiksa serializer."""
    access = headmaster_access(issuer, school)
    head = Letterhead.objects.filter(school=school).first()
    template = head.number_format if head else DEFAULT_NUMBER_FORMAT
    today = timezone.localdate()
    for _attempt in range(3):
        try:
            with transaction.atomic():
                sequence = next_sequence(school, today.year)
                return WarningLetter.objects.create(
                    school=school,
                    teacher=teacher,
                    year=today.year,
                    sequence=sequence,
                    number=format_number(template, sequence, today, school.code),
                    level=data["level"],
                    subject=data["subject"],
                    body=data["body"],
                    period_from=data.get("period_from"),
                    period_to=data.get("period_to"),
                    snapshot=data.get("snapshot") or {},
                    letterhead=letterhead_data(school),
                    signer_name=issuer.full_name,
                    signer_nip=issuer.nip or "",
                    signer_title=access.get_position_display() if access else "Kepala Sekolah",
                    issued_by=issuer,
                    issued_on=today,
                )
        except IntegrityError:
            continue  # dua surat terbit bersamaan: ambil nomor berikutnya
    raise ValidationError({"detail": "Gagal membuat nomor surat. Coba lagi."})


def cancel_letter(letter, reason):
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "Tulis alasan pembatalan."})
    if letter.status == LetterStatus.CANCELLED:
        raise ValidationError({"detail": "Surat ini sudah dibatalkan."})
    letter.status = LetterStatus.CANCELLED
    letter.cancel_reason = reason[:200]
    letter.cancelled_at = timezone.now()
    letter.save(update_fields=["status", "cancel_reason", "cancelled_at"])
    return letter
