"""Export daftar pendaftar ke Excel."""
import io

from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

KOLOM = [
    ("No. pendaftaran", lambda p: p.no_pendaftaran),
    ("Status", lambda p: p.get_status_display()),
    ("Gelombang", lambda p: p.gelombang.nama if p.gelombang_id else ""),
    ("Dikirim", lambda p: timezone.localtime(p.diajukan_pada).strftime("%d/%m/%Y %H:%M") if p.diajukan_pada else ""),
    ("Nama lengkap", lambda p: p.nama_lengkap),
    ("L/P", lambda p: p.jenis_kelamin),
    ("NISN", lambda p: p.nisn),
    ("NIK", lambda p: p.nik),
    ("Tempat lahir", lambda p: p.tempat_lahir),
    ("Tanggal lahir", lambda p: p.tanggal_lahir.strftime("%d/%m/%Y")),
    ("Agama", lambda p: p.agama),
    ("Asal sekolah", lambda p: p.asal_sekolah),
    ("Alamat", lambda p: p.alamat_lengkap),
    ("Desa", lambda p: p.desa),
    ("Kecamatan", lambda p: p.kecamatan),
    ("Kabupaten", lambda p: p.kabupaten),
    ("Ayah", lambda p: p.nama_ayah),
    ("Ibu", lambda p: p.nama_ibu),
    ("Wali", lambda p: p.nama_wali),
    ("No. WA utama", lambda p: p.no_wa_utama),
    ("Pilihan 1", lambda p: p.jurusan_pilihan_1.kode if p.jurusan_pilihan_1_id else ""),
    ("Pilihan 2", lambda p: p.jurusan_pilihan_2.kode if p.jurusan_pilihan_2_id else ""),
    ("Diterima di", lambda p: p.jurusan_diterima.kode if p.jurusan_diterima_id else ""),
    ("Ukuran seragam", lambda p: p.ukuran_seragam),
    ("Tgl daftar ulang", lambda p: p.tgl_daftar_ulang.strftime("%d/%m/%Y") if p.tgl_daftar_ulang else ""),
]


def ekspor_pendaftar(qs):
    wb = Workbook()
    ws = wb.active
    ws.title = "Pendaftar"
    ws.append([k for k, _ in KOLOM])
    for sel in ws[1]:
        sel.font, sel.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="059669")
    for p in qs.select_related("gelombang", "jurusan_pilihan_1", "jurusan_pilihan_2", "jurusan_diterima"):
        ws.append([fn(p) for _, fn in KOLOM])
    for i in range(1, len(KOLOM) + 1):
        ws.column_dimensions[get_column_letter(i)].width = 18
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
