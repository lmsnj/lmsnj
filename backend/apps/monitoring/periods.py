"""Periode laporan Monitoring: minggu / bulan / semester ini, atau rentang tanggal."""

from datetime import date, timedelta

from django.utils import timezone
from rest_framework.exceptions import ValidationError

WEEK, MONTH, SEMESTER, CUSTOM = "minggu_ini", "bulan_ini", "semester_ini", "rentang"
PERIODS = (WEEK, MONTH, SEMESTER, CUSTOM)
MAX_DAYS = 366


def period_range(period, today, date_from=None, date_to=None):
    """(awal, akhir) inklusif. Akhir tidak melewati hari ini: pertemuan yang belum terjadi tidak
    boleh dihitung sebagai target yang belum tercapai."""
    if period == WEEK:
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)
    elif period == MONTH:
        start = today.replace(day=1)
        end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    elif period == SEMESTER:
        # Semester ganjil Juli–Desember, genap Januari–Juni.
        start = date(today.year, 7, 1) if today.month >= 7 else date(today.year, 1, 1)
        end = date(today.year, 12, 31) if today.month >= 7 else date(today.year, 6, 30)
    elif period == CUSTOM:
        if date_from is None or date_to is None:
            raise ValidationError({"date_from": "Isi tanggal awal dan akhir."})
        if date_to < date_from:
            raise ValidationError({"date_to": "Tanggal akhir harus setelah tanggal awal."})
        if (date_to - date_from).days >= MAX_DAYS:
            raise ValidationError({"date_to": "Rentang maksimal satu tahun."})
        start, end = date_from, date_to
    else:
        raise ValidationError({"period": "Periode tidak dikenal."})
    return start, min(end, today) if start <= today else end


def _parse_date(text, field):
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValidationError({field: "Format tanggal YYYY-MM-DD."}) from None


def period_from_request(params, default):
    """Periode dari query string (?period=&date_from=&date_to=); kosong = pengaturan sekolah."""
    period = params.get("period") or default
    today = timezone.localdate()
    start, end = period_range(
        period,
        today,
        _parse_date(params.get("date_from"), "date_from"),
        _parse_date(params.get("date_to"), "date_to"),
    )
    return {"period": period, "date_from": start, "date_to": end}


def weeks_in(date_from, date_to):
    """Jumlah pekan (pecahan) dalam rentang, dipakai mengalikan target per pekan."""
    return max((date_to - date_from).days + 1, 0) / 7
