"""
Logika "Buat Rencana Otomatis" (SPEC bag. 7.2, langkah 3).

Semua fungsi hitung bersifat murni (tanpa database) agar mudah diuji;
`buat_rencana()` yang menyimpan hasilnya.
"""
import math
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from apps.core.choices import PROPORSI_SUMBER_DEFAULT
from apps.core.utils import akhir_bulan, daftar_bulan, tambah_bulan

from .models import TargetBulanan, TargetSumber, Tugas

# Kurva kumulatif default, diturunkan dari tabel SPEC bag. 3
# (Des–Jul: Jan 100/20, Mar 350/70, Mei 600/170, Jul 700/235).
# Sumbu x = proporsi waktu rekrutmen yang sudah berjalan (0..1).
KURVA_CALON = [(0, 0), (0.25, 100 / 700), (0.5, 350 / 700), (0.75, 600 / 700), (1, 1)]
KURVA_PENDAFTAR = [(0, 0), (0.25, 20 / 235), (0.5, 70 / 235), (0.75, 170 / 235), (1, 1)]

PEMBULATAN_CALON = 50  # 673 → 700


def bulat(x):
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def interpolasi(kurva, t):
    for (x0, y0), (x1, y1) in zip(kurva, kurva[1:]):
        if t <= x1:
            return y0 + (y1 - y0) * (t - x0) / (x1 - x0)
    return kurva[-1][1]


def total_calon_rencana(target_total, rasio_daftar, rasio_daftar_ulang):
    """Kebutuhan calon dibulatkan ke atas kelipatan 50 (200 → 673 → 700)."""
    pembagi = Decimal(rasio_daftar) * Decimal(rasio_daftar_ulang)
    if not target_total or not pembagi:
        return 0
    kebutuhan = math.ceil(Decimal(target_total) / pembagi)
    return math.ceil(kebutuhan / PEMBULATAN_CALON) * PEMBULATAN_CALON


def total_pendaftar_rencana(target_total, rasio_daftar_ulang):
    """Pendaftar yang dibutuhkan agar `target_total` daftar ulang (200 / 0,85 ≈ 235)."""
    if not target_total or not rasio_daftar_ulang:
        return 0
    return bulat(Decimal(target_total) / Decimal(rasio_daftar_ulang))


def hitung_target_bulanan(bulan_list, total_calon, total_pendaftar):
    """[(bulan, calon_kumulatif, pendaftar_kumulatif), ...] — naik dan berakhir tepat di total."""
    n = len(bulan_list)
    hasil, prev_c, prev_p = [], 0, 0
    for i, bulan in enumerate(bulan_list):
        t = (i + 1) / n
        c = total_calon if i == n - 1 else bulat(interpolasi(KURVA_CALON, t) * total_calon)
        p = total_pendaftar if i == n - 1 else bulat(interpolasi(KURVA_PENDAFTAR, t) * total_pendaftar)
        prev_c, prev_p = max(prev_c, c), max(prev_p, p)
        hasil.append((bulan, prev_c, prev_p))
    return hasil


def hitung_target_sumber(total_calon, proporsi=None):
    """Skalakan proporsi default ke total; sisa pembulatan dibagi ke pecahan terbesar."""
    proporsi = proporsi or PROPORSI_SUMBER_DEFAULT
    jumlah = sum(proporsi.values())
    mentah = {k: total_calon * v / jumlah for k, v in proporsi.items()}
    hasil = {k: math.floor(v) for k, v in mentah.items()}
    sisa = total_calon - sum(hasil.values())
    for k in sorted(mentah, key=lambda k: mentah[k] - hasil[k], reverse=True)[:sisa]:
        hasil[k] += 1
    return hasil


@dataclass
class JadwalTugas:
    template_tugas: object
    bulan: object
    tgl_tenggat: object


def jadwalkan_tugas(daftar_template_tugas, bulan_mulai, bulan_selesai):
    """
    Petakan `bulan_relatif` ke kalender. Acuan 0 = bulan terakhir rekrutmen.
    Tugas yang jatuh sebelum bulan mulai digeser ke bulan mulai.
    """
    mulai, selesai = bulan_mulai.replace(day=1), bulan_selesai.replace(day=1)
    hasil = []
    for tt in daftar_template_tugas:
        awal = tambah_bulan(selesai, tt.bulan_relatif)
        awal = min(max(awal, mulai), selesai)
        akhir = min(tambah_bulan(awal, tt.durasi_bulan - 1), selesai)
        hasil.append(JadwalTugas(tt, awal, akhir_bulan(akhir)))
    return hasil


@dataclass
class Pratinjau:
    target_total: int
    total_calon: int
    total_pendaftar: int
    target_bulanan: list
    target_sumber: dict
    jadwal_tugas: list


def susun_pratinjau(periode, target_total, total_calon, bulan_mulai, bulan_selesai, template):
    if not total_calon:
        total_calon = total_calon_rencana(target_total, periode.rasio_daftar, periode.rasio_daftar_ulang)
    total_pendaftar = total_pendaftar_rencana(target_total, periode.rasio_daftar_ulang)
    bulan_list = daftar_bulan(bulan_mulai, bulan_selesai)
    template_tugas = list(template.daftar_tugas.all()) if template else []
    return Pratinjau(
        target_total=target_total,
        total_calon=total_calon,
        total_pendaftar=total_pendaftar,
        target_bulanan=hitung_target_bulanan(bulan_list, total_calon, total_pendaftar),
        target_sumber=hitung_target_sumber(total_calon),
        jadwal_tugas=jadwalkan_tugas(template_tugas, bulan_mulai, bulan_selesai),
    )


@transaction.atomic
def buat_rencana(periode, pratinjau, kuota=None, ganti_tugas=False):
    """
    Simpan hasil pratinjau ke database:
      - periode.target_total & kuota jurusan,
      - TargetBulanan & TargetSumber (selalu diganti),
      - Tugas dari template (yang sudah ada tidak diduplikasi).
    `ganti_tugas=True` menghapus tugas dari template yang masih berstatus "belum"
    lalu membuatnya ulang sesuai jadwal baru.
    Mengembalikan jumlah tugas baru.
    """
    from apps.sekolah.models import Jurusan, KuotaJurusan

    periode.target_total = pratinjau.target_total
    periode.save(update_fields=["target_total", "updated_at"])

    if kuota:
        jurusan_valid = set(Jurusan.objects.for_sekolah(periode.sekolah_id).values_list("pk", flat=True))
        for jurusan_id, jml in kuota.items():
            if int(jurusan_id) in jurusan_valid:
                KuotaJurusan.objects.update_or_create(
                    periode=periode, jurusan_id=int(jurusan_id),
                    defaults={"kuota": jml, "sekolah_id": periode.sekolah_id},
                )

    periode.target_bulanan.all().delete()
    TargetBulanan.objects.bulk_create(
        TargetBulanan(periode=periode, sekolah_id=periode.sekolah_id, bulan=b, target_calon_kumulatif=c,
                      target_pendaftar_kumulatif=p)
        for b, c, p in pratinjau.target_bulanan
    )
    periode.target_sumber.all().delete()
    TargetSumber.objects.bulk_create(
        TargetSumber(periode=periode, sekolah_id=periode.sekolah_id, jenis_sumber=j, target_calon=n)
        for j, n in pratinjau.target_sumber.items()
    )

    if ganti_tugas:
        periode.tugas.filter(template_tugas__isnull=False, status=Tugas.Status.BELUM).delete()
    sudah_ada = set(periode.tugas.filter(template_tugas__isnull=False).values_list("template_tugas_id", flat=True))
    baru = [
        Tugas(
            periode=periode, sekolah_id=periode.sekolah_id, template_tugas=j.template_tugas,
            judul=j.template_tugas.judul, deskripsi=j.template_tugas.deskripsi,
            kategori=j.template_tugas.kategori, bulan=j.bulan, tgl_tenggat=j.tgl_tenggat,
        )
        for j in pratinjau.jadwal_tugas
        if j.template_tugas.pk not in sudah_ada
    ]
    Tugas.objects.bulk_create(baru)
    return len(baru)
