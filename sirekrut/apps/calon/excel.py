"""Import & export calon via Excel (openpyxl)."""
import io
from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.core.utils import normalisasi_wa, validasi_no_wa
from apps.promosi.models import Sumber
from apps.sekolah.models import Jurusan

from .forms import cocokkan_sekolah_asal
from .models import Calon, StatusCalon, nama_mirip

# (kunci, judul kolom). Tanda * = wajib.
KOLOM_IMPORT = [
    ("nama", "Nama calon*"),
    ("jenis_kelamin", "Jenis kelamin (L/P)*"),
    ("asal_sekolah", "Asal sekolah"),
    ("kelas", "Kelas"),
    ("jurusan_1", "Kode jurusan minat 1"),
    ("jurusan_2", "Kode jurusan minat 2"),
    ("nama_wali", "Nama orang tua/wali"),
    ("no_wa_wali", "No. WA orang tua/wali*"),
    ("no_wa_siswa", "No. WA siswa"),
    ("desa", "Desa/kelurahan"),
    ("kecamatan", "Kecamatan"),
    ("kabupaten", "Kabupaten"),
    ("kode_sumber", "Kode sumber"),
    ("catatan", "Catatan"),
    ("persetujuan", "Persetujuan wali (isi: ya)*"),
]

TEBAL = Font(bold=True, color="FFFFFF")
ISI_HEADER = PatternFill("solid", fgColor="059669")


def _teks(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _lebar_kolom(ws, lebar=22):
    for i in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(i)].width = lebar


def _simpan(wb):
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def buat_template(sekolah, periode):
    wb = Workbook()
    ws = wb.active
    ws.title = "Calon"
    ws.append([judul for _, judul in KOLOM_IMPORT])
    for sel in ws[1]:
        sel.font, sel.fill = TEBAL, ISI_HEADER
    # Kolom no. WA sebagai teks agar angka 0 di depan tidak hilang
    for kunci in ("no_wa_wali", "no_wa_siswa"):
        huruf = get_column_letter([k for k, _ in KOLOM_IMPORT].index(kunci) + 1)
        for baris in range(2, 1002):
            ws[f"{huruf}{baris}"].number_format = "@"
    _lebar_kolom(ws)
    ws.freeze_panes = "A2"

    info = wb.create_sheet("Petunjuk")
    info.append(["Isi data mulai baris 2 di sheet 'Calon'. Kolom bertanda * wajib."])
    info.append(["Persetujuan wali wajib 'ya' — hanya impor data yang walinya sudah setuju."])
    info.append(["Baris dengan no. WA wali sama dan nama mirip dengan data yang ada akan dilewati (dobel)."])
    info.append([])
    info.append(["Kode jurusan", "Nama jurusan"])
    for j in Jurusan.objects.for_sekolah(sekolah).filter(is_aktif=True):
        info.append([j.kode, j.nama])
    info.append([])
    info.append(["Kode sumber", "Nama sumber"])
    for s in Sumber.objects.for_sekolah(sekolah).filter(periode=periode):
        info.append([s.kode_unik, s.nama])
    _lebar_kolom(info, 40)
    return _simpan(wb)


@dataclass
class HasilImpor:
    dibuat: int = 0
    duplikat: list = field(default_factory=list)  # [(baris, nama)]
    galat: list = field(default_factory=list)  # [(baris, pesan)]


def impor(berkas, sekolah, periode, petugas):
    try:
        wb = load_workbook(berkas, read_only=True, data_only=True)
    except Exception:  # berkas rusak / bukan xlsx
        raise ValidationError("Berkas tidak bisa dibaca. Pastikan memakai template .xlsx dari halaman ini.")
    ws = wb["Calon"] if "Calon" in wb.sheetnames else wb.active
    baris_semua = list(ws.iter_rows(values_only=True))
    if not baris_semua:
        raise ValidationError("Berkas kosong.")

    judul_ke_kunci = {judul.lower(): k for k, judul in KOLOM_IMPORT}
    header = [_teks(h).lower() for h in baris_semua[0]]
    if not {"nama calon*", "no. wa orang tua/wali*"} <= set(header):
        raise ValidationError("Judul kolom tidak sesuai template. Unduh template terbaru lalu salin data Anda.")
    indeks = {judul_ke_kunci[h]: i for i, h in enumerate(header) if h in judul_ke_kunci}

    jurusan = {j.kode.upper(): j for j in Jurusan.objects.for_sekolah(sekolah)}
    sumber = {s.kode_unik: s for s in Sumber.objects.for_sekolah(sekolah).filter(periode=periode)}
    hasil = HasilImpor()
    sudah_dalam_berkas = []  # (no_wa, nama) agar dobel di dalam berkas juga terdeteksi

    with transaction.atomic():
        for no_baris, baris in enumerate(baris_semua[1:], start=2):
            nilai = {k: _teks(baris[i]) if i < len(baris) else "" for k, i in indeks.items()}
            if not any(nilai.values()):
                continue
            salah = []
            if not nilai.get("nama"):
                salah.append("nama kosong")
            jk = nilai.get("jenis_kelamin", "").upper()[:1]
            if jk not in ("L", "P"):
                salah.append("jenis kelamin harus L atau P")
            no_wa = nilai.get("no_wa_wali", "")
            try:
                validasi_no_wa(no_wa)
            except ValidationError:
                salah.append(f"no. WA wali tidak valid ({no_wa or 'kosong'})")
            if nilai.get("persetujuan", "").lower() not in ("ya", "y", "yes", "setuju"):
                salah.append("persetujuan wali belum 'ya'")
            j1 = jurusan.get(nilai.get("jurusan_1", "").upper()) if nilai.get("jurusan_1") else None
            if nilai.get("jurusan_1") and not j1:
                salah.append(f"kode jurusan '{nilai['jurusan_1']}' tidak dikenal")
            j2 = jurusan.get(nilai.get("jurusan_2", "").upper()) if nilai.get("jurusan_2") else None
            src = sumber.get(nilai.get("kode_sumber", "").lower()) if nilai.get("kode_sumber") else None
            if nilai.get("kode_sumber") and not src:
                salah.append(f"kode sumber '{nilai['kode_sumber']}' tidak dikenal")
            if salah:
                hasil.galat.append((no_baris, "; ".join(salah)))
                continue

            no_norm = normalisasi_wa(no_wa)
            if Calon.objects.cari_duplikat(sekolah, periode, no_norm, nilai["nama"]) or any(
                w == no_norm and nama_mirip(n, nilai["nama"]) for w, n in sudah_dalam_berkas
            ):
                hasil.duplikat.append((no_baris, nilai["nama"]))
                continue

            sa, sa_lain = cocokkan_sekolah_asal(sekolah, nilai.get("asal_sekolah"))
            Calon.objects.create(
                sekolah=sekolah, periode=periode, sumber=src, nama=nilai["nama"], jenis_kelamin=jk,
                sekolah_asal=sa, sekolah_asal_lain=sa_lain, kelas=nilai.get("kelas") or "IX",
                jurusan_minat_1=j1, jurusan_minat_2=j2, nama_wali=nilai.get("nama_wali", ""),
                no_wa_wali=no_norm, no_wa_siswa=nilai.get("no_wa_siswa", ""), alamat_desa=nilai.get("desa", ""),
                kecamatan=nilai.get("kecamatan", ""), kabupaten=nilai.get("kabupaten", ""),
                catatan=nilai.get("catatan", ""), persetujuan_data=True, petugas_followup=None,
                status=StatusCalon.BARU,
            )
            sudah_dalam_berkas.append((no_norm, nilai["nama"]))
            hasil.dibuat += 1
    return hasil


KOLOM_EKSPOR = [
    ("Tanggal terdata", lambda c: timezone.localtime(c.created_at).strftime("%d/%m/%Y %H:%M")),
    ("Nama", lambda c: c.nama),
    ("L/P", lambda c: c.jenis_kelamin),
    ("Asal sekolah", lambda c: c.nama_sekolah_asal),
    ("Kelas", lambda c: c.kelas),
    ("Jurusan minat 1", lambda c: c.jurusan_minat_1.kode if c.jurusan_minat_1_id else ""),
    ("Jurusan minat 2", lambda c: c.jurusan_minat_2.kode if c.jurusan_minat_2_id else ""),
    ("Nama wali", lambda c: c.nama_wali),
    ("No. WA wali", lambda c: c.no_wa_wali),
    ("No. WA siswa", lambda c: c.no_wa_siswa),
    ("Desa", lambda c: c.alamat_desa),
    ("Kecamatan", lambda c: c.kecamatan),
    ("Kabupaten", lambda c: c.kabupaten),
    ("Sumber", lambda c: c.sumber.nama if c.sumber_id else ""),
    ("Jenis sumber", lambda c: c.sumber.get_jenis_display() if c.sumber_id else ""),
    ("Status", lambda c: c.get_status_display()),
    ("Petugas follow-up", lambda c: (c.petugas_followup.get_full_name() or c.petugas_followup.username)
     if c.petugas_followup_id else ""),
    ("Follow-up berikutnya", lambda c: c.tgl_followup_berikutnya.strftime("%d/%m/%Y") if c.tgl_followup_berikutnya else ""),
    ("Catatan", lambda c: c.catatan),
]


def ekspor(queryset):
    wb = Workbook()
    ws = wb.active
    ws.title = "Calon"
    ws.append([j for j, _ in KOLOM_EKSPOR])
    for sel in ws[1]:
        sel.font, sel.fill = TEBAL, ISI_HEADER
    qs = queryset.select_related("sekolah_asal", "jurusan_minat_1", "jurusan_minat_2", "sumber", "petugas_followup")
    for c in qs:
        ws.append([fn(c) for _, fn in KOLOM_EKSPOR])
    _lebar_kolom(ws, 20)
    ws.freeze_panes = "A2"
    return _simpan(wb)
