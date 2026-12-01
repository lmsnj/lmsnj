"""
Membaca & membuat berkas tabel untuk import: Excel (.xlsx), Word (.docx, tabel pertama), CSV.

Word dibaca langsung dari XML-nya (tanpa paket tambahan): cukup buat tabel di Word dengan
baris pertama berisi judul kolom, persis seperti template.
"""
import csv
import io
import zipfile
from xml.etree import ElementTree as ET

from django.core.exceptions import ValidationError
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

EKSTENSI = (".xlsx", ".docx", ".csv")
UKURAN_MAKS = 5 * 1024 * 1024
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
TEBAL = Font(bold=True, color="FFFFFF")
ISI_HEADER = PatternFill("solid", fgColor="059669")


def teks(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if hasattr(v, "strftime"):
        return v.strftime("%d/%m/%Y")
    return " ".join(str(v).split())


def validasi_berkas_tabel(b):
    nama = (b.name or "").lower()
    if not nama.endswith(EKSTENSI):
        raise ValidationError("Gunakan berkas Excel (.xlsx), Word (.docx), atau CSV.")
    if b.size > UKURAN_MAKS:
        raise ValidationError("Ukuran berkas maksimal 5 MB.")


def _baca_xlsx(b, nama_sheet):
    try:
        wb = load_workbook(b, read_only=True, data_only=True)
    except Exception:
        raise ValidationError("Berkas Excel tidak bisa dibaca. Simpan ulang sebagai .xlsx lalu coba lagi.")
    ws = wb[nama_sheet] if nama_sheet and nama_sheet in wb.sheetnames else wb.worksheets[0]
    return [[teks(v) for v in baris] for baris in ws.iter_rows(values_only=True)]


def _baca_docx(b):
    try:
        with zipfile.ZipFile(b) as z:
            akar = ET.fromstring(z.read("word/document.xml"))
    except Exception:
        raise ValidationError("Berkas Word tidak bisa dibaca. Simpan ulang sebagai .docx lalu coba lagi.")
    tabel = akar.findall(f".//{W}tbl")
    if not tabel:
        raise ValidationError("Tidak ada tabel di berkas Word. Gunakan template Word dari halaman ini.")
    hasil = []
    for tbl in tabel:  # semua tabel digabung (data panjang sering terpotong jadi beberapa tabel)
        for tr in tbl.findall(f"{W}tr"):
            sel = []
            for tc in tr.findall(f"{W}tc"):
                paragraf = ["".join(t.text or "" for t in p.iter(f"{W}t")) for p in tc.findall(f".//{W}p")]
                sel.append(teks(" ".join(x for x in paragraf if x)))
            hasil.append(sel)
    return hasil


def _baca_csv(b):
    mentah = b.read()
    for kode in ("utf-8-sig", "cp1252"):
        try:
            isi = mentah.decode(kode)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValidationError("Berkas CSV tidak bisa dibaca.")
    pemisah = ";" if isi.split("\n", 1)[0].count(";") > isi.split("\n", 1)[0].count(",") else ","
    return [[teks(v) for v in baris] for baris in csv.reader(io.StringIO(isi), delimiter=pemisah)]


def baca_tabel(b, nama_sheet=None):
    """Kembalikan daftar baris (list of list of str). Baris kosong di akhir dibuang."""
    validasi_berkas_tabel(b)
    nama = b.name.lower()
    if nama.endswith(".xlsx"):
        baris = _baca_xlsx(b, nama_sheet)
    elif nama.endswith(".docx"):
        baris = _baca_docx(b)
    else:
        baris = _baca_csv(b)
    while baris and not any(baris[-1]):
        baris.pop()
    if not baris:
        raise ValidationError("Berkas kosong.")
    return baris


def normalisasi_judul(s):
    return " ".join((s or "").replace("*", " ").lower().split())


# ------------------------------------------------------------------ pembuat template


def _simpan(wb):
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def buat_xlsx(nama_sheet, kolom, petunjuk=(), acuan=(), kolom_teks=(), contoh=()):
    """kolom: daftar judul; acuan: [(judul_bagian, [[..],..])] di sheet Petunjuk."""
    wb = Workbook()
    ws = wb.active
    ws.title = nama_sheet[:31]
    ws.append(list(kolom))
    for sel in ws[1]:
        sel.font, sel.fill = TEBAL, ISI_HEADER
    for baris in contoh:
        ws.append(list(baris))
    for i, judul in enumerate(kolom, start=1):
        huruf = get_column_letter(i)
        ws.column_dimensions[huruf].width = max(14, min(40, len(judul) + 4))
        if i - 1 in kolom_teks:  # no. WA, NISN, NIK: teks agar angka 0 di depan tidak hilang
            for r in range(2, 1002):
                ws[f"{huruf}{r}"].number_format = "@"
    ws.freeze_panes = "A2"
    info = wb.create_sheet("Petunjuk")
    for p in petunjuk:
        info.append([p])
    for judul, baris_acuan in acuan:
        info.append([])
        info.append([judul])
        info[info.max_row][0].font = Font(bold=True)
        for b in baris_acuan:
            info.append(list(b))
    info.column_dimensions["A"].width = 60
    info.column_dimensions["B"].width = 40
    return _simpan(wb)


def _xml_teks(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _p(teks_, tebal=False, ukuran=None):
    rpr = ""
    if tebal or ukuran:
        rpr = "<w:rPr>" + ("<w:b/>" if tebal else "") + (f'<w:sz w:val="{ukuran}"/>' if ukuran else "") + "</w:rPr>"
    return f'<w:p><w:r>{rpr}<w:t xml:space="preserve">{_xml_teks(teks_)}</w:t></w:r></w:p>'


def buat_docx(judul, kolom, petunjuk=(), baris_kosong=15, contoh=()):
    """Template Word: judul, petunjuk, lalu tabel dengan baris judul kolom (A4 lanskap)."""
    sel_judul = "".join(
        f'<w:tc><w:tcPr><w:shd w:val="clear" w:fill="059669"/></w:tcPr>'
        f'<w:p><w:r><w:rPr><w:b/><w:color w:val="FFFFFF"/><w:sz w:val="18"/></w:rPr>'
        f'<w:t xml:space="preserve">{_xml_teks(k)}</w:t></w:r></w:p></w:tc>' for k in kolom)
    baris = [f"<w:tr>{sel_judul}</w:tr>"]
    for c in contoh:
        baris.append("<w:tr>" + "".join(f"<w:tc>{_p(v, ukuran=18)}</w:tc>" for v in c) + "</w:tr>")
    baris += ["<w:tr>" + "<w:tc><w:p/></w:tc>" * len(kolom) + "</w:tr>"] * baris_kosong
    tabel = ('<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>'
             + "".join(f'<w:{s} w:val="single" w:sz="4" w:color="999999"/>'
                       for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
             + "</w:tblBorders></w:tblPr>" + "".join(baris) + "</w:tbl>")
    isi = (_p(judul, tebal=True, ukuran=28) + "".join(_p(p, ukuran=18) for p in petunjuk) + tabel
           + '<w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>'
             '<w:pgMar w:top="720" w:right="720" w:bottom="720" w:left="720"/></w:sectPr>')
    dokumen = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
               '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
               f"<w:body>{isi}</w:body></w:document>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                   "</Types>")
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                   "</Relationships>")
        z.writestr("word/document.xml", dokumen)
    return buf.getvalue()
