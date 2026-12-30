"""Periode tagihan sekolah (pengaturan `pembayaran.periode`) dan namanya.

Pelunasan SELALU disimpan dalam bulan (0-12, bulan ke-1 = Juli), jadi periode tagihan boleh diganti
kapan saja tanpa mengubah catatan siswa: triwulan 2 = 6 bulan = Desember = semester 1.
Nama periode harus sama dengan frontend/src/utils/payments.js.
"""

MONTHS = 12
MONTH_NAMES = (
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
)  # fmt: skip

# kode: (nama periode, jumlah bulan per periode). Jumlah bulan harus membagi habis 12.
PERIODS = {
    "bulanan": ("Bulan", 1),
    "triwulan": ("Triwulan", 3),
    "caturwulan": ("Caturwulan", 4),
    "semester": ("Semester", 6),
    "tahunan": ("Tahun", 12),
}


def period_label(months, period):
    """Nama pelunasan: 6 -> "Desember" (bulanan), "Triwulan 2", "Semester 1". Jika jumlah bulan tidak
    pas dengan periodenya (sisa dari periode lama), dipakai nama bulannya."""
    name, step = PERIODS[period]
    if months == 0:
        return "Belum bayar"
    if step == 1 or months % step:
        return MONTH_NAMES[months - 1]
    return "Setahun" if step == MONTHS else f"{name} {months // step}"


def period_options(period):
    """[(bulan, nama)] dari belum bayar sampai lunas setahun."""
    step = PERIODS[period][1]
    return [(months, period_label(months, period)) for months in range(0, MONTHS + 1, step)]


def parse_period(text, period):
    """Isian Excel -> jumlah bulan. Boleh nama ("Desember", "Triwulan 2") atau nomor urut periode
    (0 = belum bayar). None jika tidak dikenal."""
    text = " ".join(str(text).split()).lower()
    for number, (months, label) in enumerate(period_options(period)):
        if text in (label.lower(), str(number)):
            return months
    return None
