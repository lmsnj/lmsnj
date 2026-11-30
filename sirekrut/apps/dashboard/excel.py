"""Export laporan rekrutmen ke Excel (satu sheet per bagian)."""
import io

from django.utils.formats import date_format
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

TEBAL = Font(bold=True, color="FFFFFF")
ISI = PatternFill("solid", fgColor="059669")
LABEL_INDIKATOR = {"hijau": "Hijau (≥100%)", "kuning": "Kuning (75–99%)", "merah": "Merah (<75%)", None: "-"}


def _sheet(wb, judul, header, baris, lebar=18):
    ws = wb.create_sheet(judul)
    ws.append(header)
    for sel in ws[1]:
        sel.font, sel.fill = TEBAL, ISI
    for b in baris:
        ws.append(["" if v is None else v for v in b])
    for i in range(1, len(header) + 1):
        ws.column_dimensions[get_column_letter(i)].width = lebar
    ws.freeze_panes = "A2"
    return ws


def nama_user(u):
    return u.get_full_name() or u.get_username()


def buat_laporan(st, sekolah):
    wb = Workbook()
    ws = wb.active
    ws.title = "Ringkasan"
    k, ind = st.kartu, st.indikator
    ws.append([f"Laporan Rekrutmen {sekolah.nama}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([f"{st.periode.nama} · per {date_format(st.hari_ini, 'DATE_FORMAT')}"])
    ws.append([])
    for label, nilai in [
        ("Target murid baru", k["target"]), ("Kebutuhan calon (rasio)", k["kebutuhan_calon"]),
        ("Calon terdata", k["calon"]), ("Pendaftar", k["pendaftar"]), ("Daftar ulang", k["daftar_ulang"]),
        ("% target tercapai (daftar ulang)", k["persen_tercapai"]),
    ]:
        ws.append([label, nilai])
    if ind.get("ada_target"):
        ws.append([])
        ws.append([f"Indikator bulan {date_format(ind['bulan'], 'YEAR_MONTH_FORMAT')}"])
        ws.append(["Calon", f"{ind['aktual_calon']} / {ind['target_calon']}", ind["persen_calon"],
                   LABEL_INDIKATOR[ind["warna_calon"]]])
        ws.append(["Pendaftar", f"{ind['aktual_pendaftar']} / {ind['target_pendaftar']}", ind["persen_pendaftar"],
                   LABEL_INDIKATOR[ind["warna_pendaftar"]]])
    ws.append([])
    ws.append(["Funnel", "Jumlah", "Konversi dari tahap sebelumnya (%)"])
    for f in st.funnel:
        ws.append([f["tahap"], f["jumlah"], f["konversi"]])
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 16

    _sheet(wb, "Bulanan", ["Bulan", "Target calon", "Aktual calon", "Target pendaftar", "Aktual pendaftar"],
           [(date_format(b["bulan"], "YEAR_MONTH_FORMAT"), b["target_calon"], b["aktual_calon"],
             b["target_pendaftar"], b["aktual_pendaftar"]) for b in st.bulanan])
    _sheet(wb, "Per jenis sumber", ["Jenis sumber", "Target calon", "Calon", "% target", "Pendaftar", "Konversi %",
                                    "Biaya (Rp)", "Biaya/calon", "Biaya/pendaftar"],
           [(d["label"], d["target"], d["calon"], d["persen_target"], d["pendaftar"], d["konversi"], d["biaya"],
             d["biaya_per_calon"], d["biaya_per_pendaftar"]) for d in st.per_jenis_sumber])
    _sheet(wb, "Per sumber", ["Sumber", "Jenis", "Calon", "Pendaftar", "Konversi %", "Biaya (Rp)", "Biaya/calon",
                              "Biaya/pendaftar"],
           [(d["sumber"].nama, d["sumber"].get_jenis_display(), d["calon"], d["pendaftar"], d["konversi"], d["biaya"],
             d["biaya_per_calon"], d["biaya_per_pendaftar"]) for d in st.per_sumber], lebar=22)
    _sheet(wb, "Sekolah asal (top 10)", ["Sekolah asal", "Calon", "% dari total", "Pendaftar"],
           [(d["nama"], d["calon"], d["porsi"], d["pendaftar"]) for d in st.per_sekolah_asal], lebar=26)
    _sheet(wb, "Per jurusan", ["Jurusan", "Kuota", "Terisi (pendaftar aktif)", "% terisi", "Sisa", "Peminat (calon)"],
           [(str(d["jurusan"]), d["kuota"], d["terisi"], d["persen_isi"], d["sisa"], d["peminat"])
            for d in st.per_jurusan], lebar=24)
    _sheet(wb, "Per kecamatan", ["Kecamatan", "Calon", "Pendaftar", "Daftar ulang", "Konversi %"],
           [(d["kecamatan"], d["calon"], d["pendaftar"], d["daftar_ulang"], d["konversi"]) for d in st.per_wilayah])
    _sheet(wb, "Perekrut", ["Perekrut", "Kategori", "Calon", "Mendaftar", "Daftar ulang"],
           [(p.nama, p.get_kategori_display(), p.jml_calon, p.jml_pendaftar, p.jml_daftar_ulang) for p in st.perekrut])
    _sheet(wb, "Kinerja tim", ["Petugas", "Tugas", "Selesai", "Terlambat", "Follow-up", "Calon ditangani"],
           [(nama_user(t["user"]), t["tugas"], t["selesai"], t["terlambat"], t["followup"], t["calon"])
            for t in st.tim])
    _sheet(wb, "Rekomendasi", ["Tingkat", "Rekomendasi"], [(t, teks) for t, teks in st.rekomendasi], lebar=90)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
