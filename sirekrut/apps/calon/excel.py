"""Export calon ke Excel. Import ada di apps/calon/impor.py (kerangka apps/core/impor.py)."""
import io

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

def _kolom_import():
    from .impor import ImporCalon

    return [(k.kunci, k.judul_template) for k in ImporCalon.kolom]


TEBAL = Font(bold=True, color="FFFFFF")
ISI_HEADER = PatternFill("solid", fgColor="059669")


def _lebar_kolom(ws, lebar=22):
    for i in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(i)].width = lebar


def _simpan(wb):
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def __getattr__(nama):  # KOLOM_IMPORT dibaca dari spesifikasi import (apps/calon/impor.py)
    if nama == "KOLOM_IMPORT":
        return _kolom_import()
    raise AttributeError(nama)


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
