"""Status pembayaran: baca (dipakai juga syarat kartu ujian), simpan, dan impor Excel."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.academics.models import validate_academic_year
from apps.accounts.models import Role
from apps.common.excel import Column, build_template, read_rows
from apps.school_settings.services import get_setting

from .models import PaymentStatus
from .periods import PERIODS, parse_period, period_label, period_options


def paid_months(student_ids, academic_year):
    """{student_id: lunas sampai bulan ke-N}. Siswa tanpa catatan = 0."""
    found = dict(
        PaymentStatus.objects.filter(student_id__in=student_ids, academic_year=academic_year).values_list(
            "student_id", "paid_months"
        )
    )
    return {student_id: found.get(student_id, 0) for student_id in student_ids}


@transaction.atomic
def save_statuses(academic_year, records, updated_by):
    """records = [{student, paid_months, note}]. Membuat atau mengubah catatan tahun ajaran itu."""
    for record in records:
        PaymentStatus.objects.update_or_create(
            student=record["student"],
            academic_year=academic_year,
            defaults={
                "paid_months": record["paid_months"],
                "note": record.get("note", ""),
                "updated_by": updated_by,
            },
        )
    return len(records)


# ---------------------------------------------------------------- impor Excel


def billing_period(school):
    """Kode periode tagihan sekolah ini (kunci PERIODS)."""
    return get_setting(school, "pembayaran.periode")


def import_columns(period):
    """Nama periode ikut di judul kolom, agar file untuk periode lain tidak terbaca keliru."""
    return [
        Column("nis", "NIS", required=True, width=14, text=True),
        Column("full_name", "Nama Siswa", width=30),
        Column("academic_year", "Tahun Ajaran", width=14, text=True),
        Column(
            "paid_until",
            f"Lunas Sampai {PERIODS[period][0]}",
            required=True,
            width=24,
            choices=[label for _, label in period_options(period)],
        ),
        Column("note", "Keterangan", width=30),
    ]


def current_year(school):
    return school.classrooms.order_by("-academic_year").values_list("academic_year", flat=True).first()


def template(school):
    year = current_year(school) or "2026/2027"
    period = billing_period(school)
    labels = [label for _, label in period_options(period)]
    return build_template(
        "Pembayaran",
        import_columns(period),
        "Template Impor Status Pembayaran",
        [
            "NIS: NIS siswa di sekolah ini. Nama Siswa hanya pengingat (tidak dipakai untuk mencocokkan).",
            f"Tahun Ajaran: kosongkan untuk memakai tahun ajaran terbaru ({year}).",
            f'Lunas Sampai {PERIODS[period][0]}: pilih dari daftar, "{labels[0]}" sampai "{labels[-1]}" '
            f"(boleh juga angka 0 sampai {len(labels) - 1}).",
        ],
        [
            ["26001", "Muhammad Rizki", "", labels[1], ""],
            ["26002", "Aisyah Putri", year, labels[-1], "Lunas"],
        ],
    )


def check_import(file, school):
    """Periksa file. Mengembalikan (baris pratinjau, fungsi simpan)."""
    default_year = current_year(school)
    period = billing_period(school)
    columns = import_columns(period)
    students = {s.nis: s for s in school.members.filter(role=Role.STUDENT).exclude(nis=None)}
    rows, records, seen = [], [], {}
    for item in read_rows(file, "Pembayaran", columns):
        data, errors = item["data"], []
        student = students.get(data["nis"])
        if student is None:
            errors.append(f"Siswa dengan NIS {data['nis']} tidak ditemukan di sekolah ini.")
        year = data["academic_year"] or default_year
        try:
            validate_academic_year(year or "")
        except DjangoValidationError as error:
            errors.extend(error.messages)
        months = parse_period(data["paid_until"], period)
        if months is None:
            labels = ", ".join(label for _, label in period_options(period))
            errors.append(f"Lunas Sampai {PERIODS[period][0]} harus salah satu dari: {labels}.")
        key = (data["nis"], year)
        if key in seen:
            errors.append(f"NIS & tahun ajaran sama dengan baris {seen[key]}.")
        seen.setdefault(key, item["row"])
        rows.append(
            {
                "row": item["row"],
                "nis": data["nis"],
                "full_name": student.full_name if student else data["full_name"],
                "academic_year": year,
                "paid_until": data["paid_until"] if months is None else period_label(months, period),
                "errors": errors,
            }
        )
        if not errors:
            records.append(
                {
                    "student": student,
                    "year": year,
                    "paid_months": months,
                    "note": data["note"],
                }
            )

    def save(updated_by=None):
        with transaction.atomic():
            for record in records:
                save_statuses(record["year"], [record], updated_by)
        return len(records)

    return rows, save


def validate_records(records, school):
    """Siswa di records harus siswa sekolah ini."""
    allowed = set(school.members.filter(role=Role.STUDENT).values_list("id", flat=True))
    outsiders = [r["student"].full_name for r in records if r["student"].id not in allowed]
    if outsiders:
        raise ValidationError({"records": f"Bukan siswa sekolah ini: {', '.join(outsiders)}."})
