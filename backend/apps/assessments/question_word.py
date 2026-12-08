"""Impor soal dari file Word (.docx) apa adanya: rumus Word & gambar ikut terbaca.

Menempel soal ke kotak teks membuat rumus Word (Insert > Equation) dan gambar hilang/rusak, karena
kotak teks hanya menerima teks polos. Di sini file .docx dibaca langsung:
- rumus Word (OMML) -> LaTeX $...$ / $$...$$ (omml.py), jadi tampil sama dengan rumus ketikan;
- gambar yang disisipkan di Word -> gambar soal/stimulus/pilihan (tanpa ZIP);
- penomoran otomatis Word (1. 2. 3. / A. B. C.) ikut dibaca;
- tabel biasa -> tabel teks | a | b |; tabel tata letak (pilihan disusun dalam tabel) -> dibaca per sel.
Hasilnya diubah menjadi format "tempel dari Word" lalu dibaca parse_text yang sama, sehingga aturan
format (Kunci:, Poin:, [esai], Stimulus:, Grup:, ...) dan pemeriksaannya persis sama.
"""

import io
import os
import re

from rest_framework.exceptions import ValidationError

from apps.common.images import MAX_IMAGE_MB, image_error

from .omml import M_NS, omml_to_latex
from .question_import import META_RE, OPTION_RE, QUESTION_RE, parse_text

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
V = "urn:schemas-microsoft-com:vml"
O = "urn:schemas-microsoft-com:office:office"

MAX_QUESTIONS = 300
MAX_IMAGES = 300
MAX_IMAGE_SIDE = 1600
# Penanda pada template: semua isi sebelum baris ini (judul, petunjuk) tidak dibaca.
START_RE = re.compile(r"^[\s=\-*#_]*MULAI\s+SOAL\b", re.IGNORECASE)
OLE_MARK = "[rumus lama tidak terbaca]"
OLE_ERROR = (
    "Ada rumus yang dibuat dengan MathType / Equation 3.0 (objek lama) sehingga tidak terbaca. "
    "Buat ulang rumus itu dengan Insert > Equation (Alt + =) atau tulis LaTeX $...$."
)


def tag(ns, name):
    return f"{{{ns}}}{name}"


# ---------------------------------------------------------------- gambar


def usable_image(name, blob):
    """Gambar dari Word -> (nama, bytes) yang lolos aturan gambar soal, atau (nama, None, pesan)."""
    ext = os.path.splitext(name)[1].lower()
    if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp") and not image_error(name, blob):
        return name, blob, None
    # BMP/TIFF atau gambar > 2 MB: ubah ke PNG/JPG yang lebih kecil.
    from PIL import Image, UnidentifiedImageError

    try:
        image = Image.open(io.BytesIO(blob))
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
        return (
            name,
            None,
            (
                f"Gambar di Word berformat {ext.lstrip('.').upper() or 'tidak dikenal'} sehingga tidak bisa dipakai. "
                "Simpan gambar itu sebagai PNG/JPG lalu sisipkan ulang (Insert > Pictures)."
            ),
        )
    image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
    buffer = io.BytesIO()
    base = os.path.splitext(name)[0]
    if image.mode in ("RGBA", "LA", "P"):
        image.save(buffer, "PNG", optimize=True)
        name = base + ".png"
    else:
        image.convert("RGB").save(buffer, "JPEG", quality=85)
        name = base + ".jpg"
    data = buffer.getvalue()
    if len(data) > MAX_IMAGE_MB * 1024 * 1024:
        return name, None, f"Gambar di Word terlalu besar (maks. {MAX_IMAGE_MB} MB). Perkecil gambarnya."
    return name, data, None


class Images:
    """Gambar yang dipakai dokumen: satu nama per gambar (gambar sama dipakai dua kali = satu file)."""

    def __init__(self, document):
        self.document = document
        self.by_rid = {}
        self.files = {}  # {nama_kecil: (nama, bytes)} -- bentuk sama dengan isi ZIP
        self.errors = {}  # {nama_kecil: pesan}

    def add(self, rid):
        if rid in self.by_rid:
            return self.by_rid[rid]
        part = self.document.part.related_parts.get(rid)
        blob = getattr(part, "blob", None)
        if not blob:
            return None
        if len(self.by_rid) >= MAX_IMAGES:
            raise ValidationError({"file": f"Dokumen berisi lebih dari {MAX_IMAGES} gambar."})
        ext = os.path.splitext(str(part.partname))[1].lower() or ".png"
        name, data, error = usable_image(f"gambar-word-{len(self.by_rid) + 1}{ext}", blob)
        if data is None:
            self.errors[name.lower()] = error
        else:
            self.files[name.lower()] = (name, data)
        self.by_rid[rid] = name
        return name


def run_images(run, images):
    """Gambar di dalam satu run Word (gambar baru, gambar lama VML)."""
    rids = [blip.get(tag(R, "embed")) for blip in run.iter(tag(A, "blip"))]
    if not rids:  # dokumen lama: <v:imagedata r:id=...>
        rids = [data.get(tag(R, "id")) for data in run.iter(tag(V, "imagedata"))]
    names = []
    for rid in dict.fromkeys(r for r in rids if r):  # gambar yang sama di Choice/Fallback = sekali
        name = images.add(rid)
        if name and name not in names:
            names.append(name)
    return names


# ---------------------------------------------------------------- penomoran otomatis


def roman(number):
    values = [(1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"),
              (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]  # fmt: skip
    out = ""
    for value, letters in values:
        while number >= value:
            out, number = out + letters, number - value
    return out


ABJAD = ["أ", "ب", "ج", "د", "هـ", "و", "ز", "ح", "ط", "ي"]


def format_number(number, fmt):
    if fmt == "upperLetter":
        return chr(64 + (number - 1) % 26 + 1)
    if fmt == "lowerLetter":
        return chr(96 + (number - 1) % 26 + 1)
    if fmt == "upperRoman":
        return roman(number).upper()
    if fmt == "lowerRoman":
        return roman(number)
    if fmt in ("arabicAbjad", "arabicAlpha"):
        return ABJAD[(number - 1) % len(ABJAD)]
    return str(number)


def setting(element, name):
    """Nilai w:val dari elemen anak, mis. <w:numFmt w:val="upperLetter"/>."""
    found = element.find(tag(W, name))
    return found.get(tag(W, "val")) if found is not None else None


class Numbering:
    """Nomor/huruf dari penomoran otomatis Word (teksnya tidak tersimpan di paragraf)."""

    def __init__(self, document):
        self.document = document
        self.nums, self.levels, self.counters = {}, {}, {}
        try:
            root = document.part.numbering_part.element
        except Exception:  # dokumen tanpa penomoran
            return
        val = tag(W, "val")
        for abstract in root.findall(tag(W, "abstractNum")):
            levels = {}
            for lvl in abstract.findall(tag(W, "lvl")):
                start = setting(lvl, "start")
                levels[lvl.get(tag(W, "ilvl"))] = (
                    int(start) if start and start.isdigit() else 1,
                    setting(lvl, "numFmt") or "decimal",
                    setting(lvl, "lvlText") or "",
                )
            self.levels[abstract.get(tag(W, "abstractNumId"))] = levels
        for num in root.findall(tag(W, "num")):
            abstract = num.find(tag(W, "abstractNumId"))
            overrides = {}
            for override in num.findall(tag(W, "lvlOverride")):
                start = override.find(tag(W, "startOverride"))
                if start is not None:
                    overrides[override.get(tag(W, "ilvl"))] = int(start.get(val))
            if abstract is not None:
                self.nums[num.get(tag(W, "numId"))] = (abstract.get(val), overrides)

    def _num_pr(self, paragraph):
        ppr = paragraph.find(tag(W, "pPr"))
        num_pr = ppr.find(tag(W, "numPr")) if ppr is not None else None
        if num_pr is None and ppr is not None and ppr.find(tag(W, "pStyle")) is not None:
            style_id = ppr.find(tag(W, "pStyle")).get(tag(W, "val"))
            style = self.document.styles.element.find(f"{tag(W, 'style')}[@{tag(W, 'styleId')}='{style_id}']")
            style_ppr = style.find(tag(W, "pPr")) if style is not None else None
            num_pr = style_ppr.find(tag(W, "numPr")) if style_ppr is not None else None
        return num_pr

    def prefix(self, paragraph):
        num_pr = self._num_pr(paragraph)
        if num_pr is None:
            return ""
        val = tag(W, "val")
        num_id = num_pr.find(tag(W, "numId"))
        ilvl = num_pr.find(tag(W, "ilvl"))
        num_id = num_id.get(val) if num_id is not None else None
        level = int(ilvl.get(val)) if ilvl is not None else 0
        if num_id not in self.nums:
            return ""
        abstract, overrides = self.nums[num_id]
        levels = self.levels.get(abstract, {})
        counters = self.counters.setdefault(num_id, {})
        start, fmt, text = levels.get(str(level), (1, "decimal", f"%{level + 1}."))
        start = overrides.get(str(level), start)
        counters[level] = counters.get(level, start - 1) + 1
        for deeper in [lvl for lvl in counters if lvl > level]:
            del counters[deeper]  # sub-daftar mulai lagi dari awal (A. setelah nomor baru)
        if fmt in ("bullet", "none"):
            return ""

        def replace(match):
            index = int(match.group(1)) - 1
            lvl_start, lvl_fmt, _ = levels.get(str(index), (1, "decimal", ""))
            return format_number(counters.get(index, lvl_start), lvl_fmt)

        return re.sub(r"%(\d)", replace, text).strip() + " "


# ---------------------------------------------------------------- paragraf & tabel


def inline_parts(node, out, names, images):
    """Teks, rumus, dan gambar di dalam paragraf (urut sesuai dokumen)."""
    for element in node:
        name = element.tag
        if name in (tag(W, "pPr"), tag(W, "del"), tag(W, "moveFrom"), tag(W, "rPr")):
            continue  # properti & teks yang dihapus (lacak perubahan) dilewati
        if name == tag(M_NS, "oMath"):
            out.append(f"${omml_to_latex(element)}$")
        elif name == tag(M_NS, "oMathPara"):
            out.append(
                "\n"
                + "\n".join(f"$${omml_to_latex(o)}$$" for o in element.findall(tag(M_NS, "oMath")))
                + "\n"
            )
        elif name == tag(W, "r"):
            for piece in element:
                kind = piece.tag
                if kind == tag(W, "t"):
                    out.append(piece.text or "")
                elif kind == tag(W, "tab"):
                    out.append(" ")
                elif kind in (tag(W, "br"), tag(W, "cr")):
                    out.append("\n")
                elif kind == tag(W, "noBreakHyphen"):
                    out.append("-")
                elif kind == tag(W, "object"):
                    ole = piece.find(tag(O, "OLEObject"))
                    if ole is not None and (ole.get("ProgID") or "").lower().startswith("equation"):
                        out.append(OLE_MARK)
                    else:
                        names += run_images(piece, images)
                elif kind != tag(W, "rPr"):
                    names += run_images(piece, images)
        else:  # hyperlink, ins (lacak perubahan), smartTag, sdt, fldSimple, ...
            inline_parts(element, out, names, images)


def paragraph_text(paragraph, numbering, images):
    out, names = [], []
    inline_parts(paragraph, out, names, images)
    return numbering.prefix(paragraph) + "".join(out), names


def cell_paragraphs(cell):
    return [p for p in cell.iter(tag(W, "p"))]


def escape_cell(text):
    return " ".join(text.split()).replace("|", "\\|")


class Lines:
    """Kumpulan baris berformat "tempel dari Word"."""

    def __init__(self):
        self.lines = []

    def last_option(self):
        for index in range(len(self.lines) - 1, -1, -1):
            if self.lines[index].strip():
                line = self.lines[index]
                return index if OPTION_RE.match(line) and "[gambar:" not in line.lower() else None
        return None

    def add(self, text, names):
        rows = text.replace("\r", "").split("\n")
        rows = [row.rstrip() for row in rows]
        while rows and not rows[-1].strip() and len(rows) > 1:
            rows.pop()
        names = list(names)
        if names and any(row.strip() for row in rows):
            first = next(i for i, row in enumerate(rows) if row.strip())
            if OPTION_RE.match(rows[first]):
                rows[first] += f" [gambar: {names.pop(0)}]"  # gambar di baris pilihan = gambar pilihan
            self.lines += rows
        elif names:
            option = self.last_option()
            if option is not None:  # gambar di baris sendiri tepat setelah "A." = gambar pilihan A
                self.lines[option] += f" [gambar: {names.pop(0)}]"
        else:
            self.lines += rows
        self.lines += [f"Gambar: {name}" for name in names]


def image_only(parts):
    return any(names for _, names in parts) and not any(text.strip() for text, _ in parts)


def row_question_images(cells):
    """Baris tabel tata letak berisi sel soal ("1. ...") + sel yang hanya berisi gambar -> nama gambarnya."""
    if not any(parts and QUESTION_RE.match(parts[0][0]) for parts, _ in cells):
        return []
    return [name for parts, _ in cells if image_only(parts) for _, names in parts for name in names]


# Gaya Heading/Judul = judul bagian lembar soal (mis. "أ. اِخْتَرِ ..." / "A. Pilihlah ..."): tidak diimpor,
# agar tidak terbaca sebagai pilihan jawaban.
HEADING_STYLE_RE = re.compile(r"^(heading|title|subtitle|judul)", re.IGNORECASE)


def is_heading(paragraph):
    style = paragraph.find(f"{tag(W, 'pPr')}/{tag(W, 'pStyle')}")
    return style is not None and bool(HEADING_STYLE_RE.match(style.get(tag(W, "val")) or ""))


def read_table(table, numbering, images, lines):
    rows = []
    for row in table.findall(tag(W, "tr")):
        cells = []
        for cell in row.findall(tag(W, "tc")):
            parts = [paragraph_text(p, numbering, images) for p in cell_paragraphs(cell)]
            span = cell.find(f"{tag(W, 'tcPr')}/{tag(W, 'gridSpan')}")
            cells.append((parts, int(span.get(tag(W, "val"))) if span is not None else 1))
        rows.append(cells)
    firsts = [parts[0][0] for cells in rows for parts, _ in cells if parts]
    if any(QUESTION_RE.match(t) or OPTION_RE.match(t) or META_RE.match(t) for t in firsts):
        # Tabel tata letak (mis. pilihan A-D disusun 2 kolom): baca sel demi sel seperti paragraf.
        for cells in rows:
            side_images = row_question_images(cells)
            for parts, _ in cells:
                if side_images and image_only(parts):
                    continue
                for text, names in parts:
                    lines.add(text, names)
            # Gambar di kolom samping soal (lembar soal bergambar) = gambar soal, bukan gambar pilihan terakhir.
            lines.lines += [f"Gambar: {name}" for name in side_images]
        return
    table_rows, table_images = [], []
    for cells in rows:
        out = []
        for parts, span in cells:
            out.append(escape_cell(" ".join(text for text, _ in parts)))
            out += ["<"] * (span - 1)
            table_images += [name for _, names in parts for name in names]
        table_rows.append(out)
    table_rows = [r for r in table_rows if any(c.strip() and c != "<" for c in r)]
    if not table_rows:
        return
    width = max(len(r) for r in table_rows)
    table_rows = [r + [""] * (width - len(r)) for r in table_rows]
    text = ["| " + " | ".join(table_rows[0]) + " |", "|" + "---|" * width]
    text += ["| " + " | ".join(r) + " |" for r in table_rows[1:]]
    lines.add("\n".join(text), table_images)


def document_lines(document):
    numbering, images, lines = Numbering(document), Images(document), Lines()

    def walk(container):
        for element in container:
            if element.tag == tag(W, "p"):
                if is_heading(element):
                    continue
                text, names = paragraph_text(element, numbering, images)
                if START_RE.match(text):
                    lines.lines.clear()  # template: buang judul & petunjuk di atas penanda
                    continue
                lines.add(text, names)
            elif element.tag == tag(W, "tbl"):
                read_table(element, numbering, images, lines)
            elif element.tag == tag(W, "sdt"):
                content = element.find(tag(W, "sdtContent"))
                if content is not None:
                    walk(content)

    walk(document.element.body)
    return lines.lines, images


def parse_word(file):
    """File .docx -> (soal seperti parse_text, gambar {nama: (nama, bytes)}, error gambar {nama: pesan})."""
    from docx import Document

    from apps.learning_media.importers.documents import check_zip

    if file is None:
        raise ValidationError({"file": "Pilih file Word (.docx) yang berisi soal."})
    ext = os.path.splitext(file.name)[1].lower()
    if ext == ".doc":
        raise ValidationError(
            {"file": "File .doc (Word lama) tidak bisa dibaca. Buka di Word lalu Simpan Sebagai .docx."}
        )
    if ext != ".docx":
        raise ValidationError({"file": "Gunakan file Word berformat .docx."})
    check_zip(file, "Word (.docx)")
    try:
        document = Document(file)
    except Exception:
        raise ValidationError({"file": "Dokumen Word tidak bisa dibaca. Simpan ulang sebagai .docx."})
    lines, images = document_lines(document)
    items = parse_text("\n".join(lines))
    if not items:
        raise ValidationError(
            {
                "file": 'Tidak ada soal yang dikenali. Awali setiap soal dengan nomor, mis. "1." (lihat template).'
            }
        )
    if len(items) > MAX_QUESTIONS:
        raise ValidationError({"file": f"Maksimal {MAX_QUESTIONS} soal sekali impor."})
    for item in items:
        if OLE_MARK in str(item["data"]):
            item["errors"].append(OLE_ERROR)
    return items, images.files, images.errors
