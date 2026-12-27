"""Data wali kelas per rombel-semester (RPT-D01..D04): kokurikuler, ekstrakurikuler, ketidakhadiran (hari),
catatan wali kelas. Dipakai layar Wali Kelas, leger, dan cetak rapor."""

from collections import Counter, defaultdict

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.attendance.models import Attendance, AttendanceStatus

from . import grades, locks, printing
from .models import AttendanceSource, Extracurricular, SemesterRecord, StudentExtra

DEFAULT_NOTE_LIMIT = 500
ABSENCE_FIELDS = {
    AttendanceStatus.SICK: "sick",
    AttendanceStatus.PERMIT: "permit",
    AttendanceStatus.ABSENT: "absent",
}


def note_limit(school):
    """Batas panjang catatan wali kelas (agar rapor muat satu halaman); diatur di template cetak rapor."""
    return int(printing.template_for(school)["options"].get("note_max_length") or DEFAULT_NOTE_LIMIT)


def days_absent(entries):
    """entries: [(tanggal, status presensi)] satu siswa -> {"sick", "permit", "absent"} dalam HARI.

    Satu tanggal dihitung tidak hadir hanya jika siswa tidak Hadir di sesi mana pun hari itu; jenisnya status
    terbanyak hari itu (seri: Sakit, lalu Izin, lalu Alpa)."""
    per_day = defaultdict(list)
    for day, status in entries:
        per_day[day].append(status)
    result = {"sick": 0, "permit": 0, "absent": 0}
    order = [AttendanceStatus.SICK, AttendanceStatus.PERMIT, AttendanceStatus.ABSENT]
    for statuses in per_day.values():
        if AttendanceStatus.PRESENT in statuses:
            continue
        counts = Counter(statuses)
        top = max(order, key=lambda s: (counts[s], -order.index(s)))
        if counts[top]:
            result[ABSENCE_FIELDS[top]] += 1
    return result


def auto_co_curricular(class_group, term):
    """{id siswa: (predikat, teks)} kokurikuler otomatis dari predikat rata-rata nilai (seperti leger lama)."""
    curricula = grades.curricula_for(class_group, term)
    students, predicates = grades.sheet(class_group, term, curricula)
    texts, _ = grades.description_lookup(class_group, term)
    result = {}
    for student in students:
        value = grades.exact_average([c["score"] for c in student["cells"].values()])
        predicate = grades.predicate_for_average(predicates, value)
        result[student["id"]] = (
            predicate.name if predicate else "",
            texts.get((None, predicate.id), "") if predicate else "",
            value,
        )
    return result


def sheet(class_group, term):
    members = grades.members_of(class_group, term)
    ids = [m.student_id for m in members]
    records = {r.student_id: r for r in SemesterRecord.objects.filter(term=term, student_id__in=ids)}
    extras = defaultdict(list)
    for extra in StudentExtra.objects.filter(term=term, student_id__in=ids).select_related("extracurricular"):
        extras[extra.student_id].append(
            {"id": extra.id, "extracurricular": extra.extracurricular_id, "name": extra.extracurricular.name,
             "score": extra.score, "description": extra.description}
        )  # fmt: skip
    auto = auto_co_curricular(class_group, term)
    rows = []
    for member in members:
        record = records.get(member.student_id)
        predicate, auto_text, average = auto.get(member.student_id, ("", "", None))
        edited = bool(record and record.co_curricular_edited)
        rows.append(
            {
                "id": member.student_id,
                "number": member.number,
                "full_name": member.student.full_name,
                "has_account": member.student.user_id is not None,
                "average": average,
                "co_curricular_predicate": predicate,
                "co_curricular": record.co_curricular if edited else auto_text,
                "co_curricular_edited": edited,
                "sick": record.sick if record else None,
                "permit": record.permit if record else None,
                "absent": record.absent if record else None,
                "attendance_source": record.attendance_source if record else "",
                "homeroom_note": record.homeroom_note if record else "",
                "extras": extras[member.student_id],
            }
        )
    return rows


def _days(value, label, number):
    if value in (None, ""):
        return None
    if isinstance(value, bool) or not str(value).isdigit() or int(value) > 200:
        raise ValidationError({"records": [f"Baris {number}: {label} diisi jumlah hari 0-200."]})
    return int(value)


@transaction.atomic
def save_records(class_group, term, records, user):
    """records: [{student, co_curricular?, sick?, permit?, absent?, homeroom_note?, extras?}].
    co_curricular kosong/null = kembali otomatis; extras = daftar lengkap ekskul siswa (mengganti yang lama).
    """
    locks.ensure_editable(class_group, term)
    school = class_group.school
    members = {m.student_id: m for m in grades.members_of(class_group, term)}
    active = {e.id: e for e in Extracurricular.objects.filter(school=school)}
    limit = note_limit(school)
    saved = 0
    for number, item in enumerate(records, start=1):
        student_id = item.get("student")
        if student_id not in members:
            raise ValidationError({"records": [f"Baris {number}: siswa bukan anggota rombel ini."]})
        record, _ = SemesterRecord.objects.get_or_create(
            student_id=student_id, term=term, defaults={"school": school, "class_group": class_group}
        )
        record.class_group = class_group
        if "co_curricular" in item:
            text = (item["co_curricular"] or "").strip()
            record.co_curricular, record.co_curricular_edited = text, bool(text)
        manual_attendance = False
        for field, label in (("sick", "Sakit"), ("permit", "Izin"), ("absent", "Tanpa keterangan")):
            if field in item:
                value = _days(item[field], label, number)
                if value != getattr(record, field):
                    setattr(record, field, value)
                    manual_attendance = True
        if manual_attendance:
            record.attendance_source = AttendanceSource.MANUAL
        if "homeroom_note" in item:
            note = (item["homeroom_note"] or "").strip()
            if len(note) > limit:
                raise ValidationError(
                    {
                        "records": [
                            f"Baris {number}: catatan wali kelas maksimal {limit} karakter (agar muat satu halaman)."
                        ]
                    }
                )
            record.homeroom_note = note
        record.updated_by = user
        record.save()
        if "extras" in item:
            _save_extras(school, term, student_id, item["extras"] or [], active, number)
        saved += 1
    return saved


def _save_extras(school, term, student_id, extras, active, number):
    seen = set()
    StudentExtra.objects.filter(student_id=student_id, term=term).delete()
    for order, extra in enumerate(extras):
        extracurricular = active.get(extra.get("extracurricular"))
        if extracurricular is None:
            raise ValidationError({"records": [f"Baris {number}: pilih ekstrakurikuler yang terdaftar."]})
        if extracurricular.id in seen:
            raise ValidationError({"records": [f"Baris {number}: {extracurricular.name} dipilih dua kali."]})
        seen.add(extracurricular.id)
        score = extra.get("score")
        if score in ("", None):
            score = None
        elif isinstance(score, bool) or not str(score).isdigit() or int(score) > 100:
            raise ValidationError({"records": [f"Baris {number}: nilai {extracurricular.name} diisi 0-100."]})
        StudentExtra.objects.create(
            school=school, student_id=student_id, term=term, extracurricular=extracurricular,
            score=int(score) if score is not None else None,
            description=(extra.get("description") or "").strip(), order=order,
        )  # fmt: skip


@transaction.atomic
def pull_attendance(class_group, term, user):
    """Isi S/I/A (hari) dari presensi LMS di kelas yang terhubung, dalam rentang semester. Isian yang diubah
    wali kelas secara manual tidak ditimpa."""
    locks.ensure_editable(class_group, term)
    if class_group.classroom_id is None:
        raise ValidationError({"detail": "Rombel ini belum dihubungkan ke kelas LMS (Pengaturan > Rombel)."})
    start, end = grades.term_window(term)
    members = grades.members_of(class_group, term)
    by_user = {m.student.user_id: m.student_id for m in members if m.student.user_id}
    entries = defaultdict(list)
    queryset = Attendance.objects.filter(
        session__teaching_assignment__classroom_id=class_group.classroom_id,
        session__starts_at__gte=start,
        session__starts_at__lt=end,
        student_id__in=by_user.keys(),
    ).values_list("student_id", "session__starts_at", "status")
    tz = timezone.get_current_timezone()
    for user_id, starts_at, status in queryset:
        entries[by_user[user_id]].append((starts_at.astimezone(tz).date(), status))
    summary = {"updated": 0, "kept_manual": 0, "without_account": len(members) - len(by_user)}
    existing = {
        r.student_id: r for r in SemesterRecord.objects.filter(term=term, student_id__in=by_user.values())
    }
    for student_id in by_user.values():
        record = existing.get(student_id)
        if (
            record
            and record.attendance_source == AttendanceSource.MANUAL
            and any(v is not None for v in (record.sick, record.permit, record.absent))
        ):
            summary["kept_manual"] += 1
            continue
        if record is None:
            record = SemesterRecord(school=class_group.school, student_id=student_id, term=term)
        record.class_group = class_group
        days = days_absent(entries.get(student_id, []))
        record.sick, record.permit, record.absent = days["sick"], days["permit"], days["absent"]
        record.attendance_source = AttendanceSource.LMS
        record.updated_by = user
        record.save()
        summary["updated"] += 1
    return summary


def reset_attendance(class_group, term, student_ids):
    """Kembalikan isian manual agar ikut tarikan presensi berikutnya."""
    locks.ensure_editable(class_group, term)
    return SemesterRecord.objects.filter(term=term, student_id__in=student_ids).update(
        attendance_source=AttendanceSource.LMS
    )
