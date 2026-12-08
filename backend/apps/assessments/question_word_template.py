"""Template Word (.docx) soal asesmen: petunjuk + contoh soal yang LANGSUNG bisa diimpor.

Contoh rumus dibuat sebagai rumus Word asli (Insert > Equation), dan contoh gambar sebagai gambar
sisipan, supaya guru cukup mengganti isinya. Semua contoh diuji lolos impor (test_word_import.py).
"""

import io
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

# Harus cocok dengan question_word.START_RE (isi di atas baris ini tidak dibaca).
START_LINE = "===== MULAI SOAL (jangan hapus baris ini; contoh di bawahnya boleh dihapus/diganti) ====="
GREEN = RGBColor(0x1F, 0x8A, 0x4C)
GREY = RGBColor(0x47, 0x55, 0x69)

# ---------------------------------------------------------------- rumus Word (OMML)

MATH_FONT = '<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/></w:rPr>'


def r(text):
    return f'<m:r>{MATH_FONT}<m:t xml:space="preserve">{escape(str(text))}</m:t></m:r>'


def frac(num, den):
    return f"<m:f><m:num>{wrap(num)}</m:num><m:den>{wrap(den)}</m:den></m:f>"


def sup(base, power):
    return f"<m:sSup><m:e>{wrap(base)}</m:e><m:sup>{wrap(power)}</m:sup></m:sSup>"


def sqrt(body):
    return f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>{wrap(body)}</m:e></m:rad>'


def integral(lower, upper, body):
    return (f'<m:nary><m:naryPr><m:limLoc m:val="subSup"/></m:naryPr><m:sub>{wrap(lower)}</m:sub>'
            f"<m:sup>{wrap(upper)}</m:sup><m:e>{wrap(body)}</m:e></m:nary>")  # fmt: skip


def paren(body, beg="(", end=")"):
    return (f'<m:d><m:dPr><m:begChr m:val="{escape(beg)}"/><m:endChr m:val="{escape(end)}"/></m:dPr>'
            f"<m:e>{wrap(body)}</m:e></m:d>")  # fmt: skip


def matrix(rows):
    body = "".join("<m:mr>" + "".join(f"<m:e>{wrap(c)}</m:e>" for c in row) + "</m:mr>" for row in rows)
    return f"<m:m>{body}</m:m>"


def cases(rows):
    return paren("<m:eqArr>" + "".join(f"<m:e>{wrap(row)}</m:e>" for row in rows) + "</m:eqArr>", "{", "")


def wrap(value):
    """Teks biasa -> run rumus; potongan XML rumus dibiarkan."""
    value = str(value)
    return value if value.startswith("<m:") else r(value)


def add_math(paragraph, xml, display=False):
    math = f"<m:oMath>{xml}</m:oMath>"
    if display:
        math = f"<m:oMathPara>{math}</m:oMathPara>"
    element = parse_xml(f'<m:wrap {nsdecls("m", "w")}>{math}</m:wrap>')[0]
    paragraph._p.append(element)


# ---------------------------------------------------------------- gambar contoh


def _canvas(width, height):
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", (width, height), "white")
    try:
        font = ImageFont.load_default(size=26)
    except TypeError:  # Pillow lama tanpa ukuran huruf
        font = ImageFont.load_default()
    return image, ImageDraw.Draw(image), font


def _png(image):
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=True)
    buffer.seek(0)
    return buffer


def triangle_image():
    image, draw, font = _canvas(420, 300)
    a, b, c = (60, 250), (360, 250), (60, 40)
    draw.polygon([a, b, c], outline="black", width=4)
    draw.rectangle([60, 222, 88, 250], outline="black", width=3)  # tanda siku-siku
    draw.text((15, 130), "6 cm", fill="black", font=font)
    draw.text((180, 258), "8 cm", fill="black", font=font)
    draw.text((225, 115), "x", fill="black", font=font)
    return _png(image)


def graph_image(kind):
    """Grafik kecil: parabola terbuka ke atas / garis lurus / parabola terbuka ke bawah."""
    image, draw, font = _canvas(260, 200)
    ox, oy = 130, 100
    draw.line([(10, oy), (250, oy)], fill="grey", width=2)
    draw.line([(ox, 10), (ox, 190)], fill="grey", width=2)
    points = []
    for step in range(-60, 61):
        x = step / 20  # -3 .. 3
        y = {"up": x * x - 4, "line": x, "down": 4 - x * x}[kind]
        points.append((ox + x * 35, oy - y * 18))
    draw.line(points, fill=(31, 138, 76), width=4)
    return _png(image)


# ---------------------------------------------------------------- dokumen


GUIDE = [
    ("1. Pertanyaan", "Awali setiap soal dengan nomor (1. 2. 3. ...). Penomoran otomatis Word juga boleh."),
    ("A. B. C. D. E.", "Pilihan jawaban, satu per baris (penomoran otomatis huruf juga boleh). "
                       "Tulis *B. untuk menandai kunci, atau pakai baris Kunci:."),
    ("Kunci: A", "Jawaban benar. PG kompleks: Kunci: A, C. Kategori: Kunci: B, S, B."),
    ("Poin: 2", "Opsional. Bawaan: PG 1 poin, esai 5 poin."),
    ("[esai] [pg kompleks] [kategori] [isian] [seret] [jodohkan]",
     "Jenis soal, ditulis setelah nomor. Tanpa penanda = PG; soal tanpa pilihan = esai."),
    ("Rumus", "Pakai Insert > Equation (Alt + =) di Word: pecahan, akar, pangkat, integral, limit, sigma, "
              "matriks, sistem persamaan, simbol Yunani otomatis terbaca. Boleh juga mengetik LaTeX $...$."),
    ("Gambar", "Insert > Pictures (gambar 'In Line with Text'). Gambar di bawah kalimat soal = gambar soal; "
               "di bawah Stimulus = gambar stimulus; di baris pilihan (A. lalu gambar) = gambar pilihan. "
               "Satu gambar per soal / per pilihan. Tidak perlu ZIP."),
    ("Stimulus: ...", "Bacaan/tabel/gambar untuk soal sesudahnya. Beberapa soal satu bacaan: beri Grup: G1."),
    ("Tabel", "Tabel Word biasa ikut terbaca sebagai tabel (baris pertama = judul kolom)."),
    ("Label: Sesuai / Tidak sesuai", "Opsional untuk soal kategori (bawaan Benar / Salah)."),
    ("Arah: rtl", "Untuk soal berbahasa Arab (baris di bawah soal). Ketik/salin teks Arab berharakat langsung; "
                  "harakat disimpan apa adanya. Pilihan boleh A. B. C. atau أ. ب. ج. د.; kunci boleh huruf Arab "
                  "(Kunci: أ). Paragraf Arab boleh diatur kanan-ke-kiri di Word (Home > tombol arah teks ¶)."),
    ("Hindari", "Rumus MathType / Equation 3.0 lama, gambar di dalam kotak teks (Text Box), penomoran "
                "otomatis di dalam bacaan, dan file .doc (simpan sebagai .docx)."),
]  # fmt: skip


class Builder:
    def __init__(self):
        self.document = Document()
        style = self.document.styles["Normal"]
        style.font.name = "Calibri"
        style.font.size = Pt(11)
        section = self.document.sections[0]
        section.left_margin = section.right_margin = Cm(2)
        section.top_margin = section.bottom_margin = Cm(2)
        # Huruf Arab (complex script) lebih besar & berfont Arab, agar harakat terbaca jelas di Word.
        rpr = style.element.get_or_add_rPr()
        rpr.rFonts.set(qn("w:cs"), "Traditional Arabic")
        size = OxmlElement("w:szCs")
        size.set(qn("w:val"), "32")
        rpr.append(size)

    def para(self, *parts, bold=False, color=None, size=None, space=2, rtl=False, container=None, style=None):
        """Paragraf dari potongan: teks biasa atau ("math", xml) atau ("image", buffer, lebar_cm).
        `rtl=True` = paragraf Arab (kanan-ke-kiri), seperti yang diatur guru di Word.
        `container` = sel tabel (bawaan: dokumen), `style` = gaya paragraf (mis. "Heading 1")."""
        paragraph = (container or self.document).add_paragraph(style=style)
        if rtl:
            # Sebelum spacing: Word menolak file jika urutan elemen pPr tidak sesuai skema.
            paragraph._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
        paragraph.paragraph_format.space_after = Pt(space)
        for part in parts:
            if isinstance(part, tuple) and part[0] == "math":
                add_math(paragraph, part[1])
            elif isinstance(part, tuple) and part[0] == "image":
                paragraph.add_run().add_picture(part[1], width=Cm(part[2]))
            else:
                run = paragraph.add_run(part)
                if rtl:
                    run._r.get_or_add_rPr().append(OxmlElement("w:rtl"))
                run.bold = bold
                if color:
                    run.font.color.rgb = color
                if size:
                    run.font.size = Pt(size)
        return paragraph

    def display(self, xml):
        paragraph = self.document.add_paragraph()
        add_math(paragraph, xml, display=True)

    def table(self, rows, widths=None, header_color=None):
        table = self.document.add_table(rows=0, cols=len(rows[0]))
        table.style = "Table Grid"
        for index, values in enumerate(rows):
            cells = table.add_row().cells
            for cell, value in zip(cells, values):
                cell.text = ""
                run = cell.paragraphs[0].add_run(value)
                if index == 0:
                    run.bold = True
                    if header_color:
                        run.font.color.rgb = header_color
                run.font.size = Pt(10)
        if widths:
            for row in table.rows:
                for cell, width in zip(row.cells, widths):
                    cell.width = Cm(width)
        return table

    def bytes(self):
        buffer = io.BytesIO()
        self.document.save(buffer)
        return buffer.getvalue()


def M(xml):
    return ("math", xml)


def build_word_template(school_name=""):
    b = Builder()
    title = b.para("Template Soal Asesmen (Word)", bold=True, size=18, color=GREEN, space=0)
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    b.para(
        f"{school_name} - " if school_name else "",
        "Isi soal di bawah baris MULAI SOAL, simpan sebagai .docx, lalu unggah di menu Impor Soal > "
        "Unggah Word. Rumus Word dan gambar ikut terbaca otomatis.",
        color=GREY,
        space=8,
    )
    b.para("Petunjuk singkat", bold=True, size=13)
    b.table([("Tulis", "Keterangan")] + GUIDE, widths=[4.5, 12.5], header_color=GREEN)
    b.para("", space=6)
    b.para(
        "Semua teks di atas baris MULAI SOAL tidak dibaca (boleh dibiarkan). "
        "Contoh di bawah sudah lolos impor; ganti dengan soal Anda.",
        color=GREY,
        space=8,
    )
    b.para(START_LINE, bold=True, color=GREEN, space=10)

    # 1. Pecahan
    b.para("1. Nilai dari ", M(frac(1, 2) + r("+") + frac(1, 4)), " adalah ...")
    b.para("A. ", M(frac(3, 4)))
    b.para("B. ", M(frac(2, 6)))
    b.para("C. ", M(frac(1, 6)))
    b.para("D. ", M(frac(2, 4)))
    b.para("Kunci: A")
    b.para("Poin: 2", space=10)

    # 2. Akar & pangkat
    b.para("2. Hasil dari ", M(sqrt(16) + r("+") + sup(2, 3)), " adalah ...")
    for letter, value in zip("ABCD", ["12", "10", "14", "6"]):
        b.para(f"{letter}. {value}")
    b.para("Kunci: A", space=10)

    # 3. Gambar soal
    b.para("3. Perhatikan gambar segitiga siku-siku berikut.")
    b.para(("image", triangle_image(), 6))
    b.para("Panjang sisi miring ", M(r("x")), " adalah ...")
    for letter, value in zip("ABCD", ["10 cm", "12 cm", "14 cm", "100 cm"]):
        b.para(f"{letter}. {value}")
    b.para("Kunci: A", space=10)

    # 4. Integral tentu
    b.para(
        "4. Nilai dari ", M(integral(0, 2, paren(r("3") + sup("x", 2) + r("+1")) + r("dx"))), " adalah ..."
    )
    for letter, value in zip("ABCD", ["10", "12", "8", "6"]):
        b.para(f"{letter}. {value}")
    b.para("Kunci: A", space=10)

    # 5. Matriks
    b.para("5. Determinan matriks ", M(r("A=") + paren(matrix([[2, 1], [3, 4]]))), " adalah ...")
    for letter, value in zip("ABCD", ["5", "11", "-5", "8"]):
        b.para(f"{letter}. {value}")
    b.para("Kunci: A", space=10)

    # 6. Pilihan bergambar
    b.para("6. Grafik fungsi ", M(r("y=") + sup("x", 2) + r("-4")), " ditunjukkan oleh gambar ...")
    for letter, kind in zip("ABC", ["up", "line", "down"]):
        b.para(f"{letter}. ", ("image", graph_image(kind), 3.5))
    b.para("Kunci: A", space=10)

    # 7. Esai + rumus baris sendiri (sistem persamaan)
    b.para("7. [esai] Tentukan nilai ", M(r("x")), " dan ", M(r("y")), " dari sistem persamaan berikut.")
    b.display(cases([r("x+y=5"), r("2x-y=1")]))
    b.para("Poin: 5", space=10)

    # 8. PG kompleks + LaTeX ketikan
    b.para("8. [pg kompleks] Bilangan yang nilainya sama dengan ", M(frac(1, 2)), " adalah ...")
    b.para("A. ", M(frac(2, 4)))
    b.para("B. ", M(r("0,5")))
    b.para("C. $\\frac{3}{5}$")  # rumus juga boleh diketik LaTeX di antara tanda $
    b.para("D. 50%")
    b.para("Kunci: A, B, D", space=10)

    # 9-10. Stimulus + tabel + grup
    b.para("Stimulus: Perhatikan tabel nilai ulangan berikut.")
    b.table([("Nama", "Nilai"), ("Ani", "90"), ("Budi", "75")], widths=[4, 3])
    b.para("9. [kategori] Tentukan kesesuaian setiap pernyataan dengan tabel.")
    b.para("A. Nilai Ani lebih tinggi daripada nilai Budi.")
    b.para("B. Rata-rata nilai keduanya adalah 80.")
    b.para("Label: Sesuai / Tidak sesuai")
    b.para("Kunci: S, T")
    b.para("Grup: G1", space=10)
    b.para("10. Selisih nilai Ani dan Budi adalah ...")
    for letter, value in zip("ABC", ["15", "10", "25"]):
        b.para(f"{letter}. {value}")
    b.para("Kunci: A")
    b.para("Grup: G1", space=10)

    # 11. Isian
    b.para("11. [isian] Hasil dari ", M(sup(5, 2)), " adalah [[25]].", space=10)

    # 12. Bahasa Arab: kalimat Indonesia + kata Arab (arah otomatis)
    b.para("12. Arti kata «الْكِتَابُ» dalam bahasa Indonesia adalah ...")
    for letter, value in zip("ABCD", ["Buku", "Pena", "Meja", "Tas"]):
        b.para(f"{letter}. {value}")
    b.para("Kunci: A", space=10)

    # 13-14. Bahasa Arab penuh: bacaan berharakat, pilihan huruf Arab, paragraf kanan-ke-kiri
    b.para(
        "Stimulus: ",
        "ذَهَبَ أَحْمَدُ إِلَى الْمَدْرَسَةِ صَبَاحًا، وَقَرَأَ الْكِتَابَ فِي الْفَصْلِ.",
        rtl=True,
    )
    b.para("13. إِلَى أَيْنَ ذَهَبَ أَحْمَدُ؟", rtl=True)
    for letter, value in zip(
        "أبجد", ["إِلَى الْمَدْرَسَةِ", "إِلَى السُّوْقِ", "إِلَى الْبَيْتِ", "إِلَى الْمَسْجِدِ"]
    ):
        b.para(f"{letter}. {value}", rtl=True)
    b.para("Kunci: أ")
    b.para("Arah: rtl")
    b.para("Grup: G2", space=10)
    b.para("14. [kategori] حَدِّدْ صِحَّةَ الْعِبَارَاتِ التَّالِيَةِ.", rtl=True)
    b.para("A. ذَهَبَ أَحْمَدُ صَبَاحًا.", rtl=True)
    b.para("B. قَرَأَ أَحْمَدُ الْكِتَابَ فِي الْبَيْتِ.", rtl=True)
    b.para("Label: صَحِيحٌ / خَطَأٌ")
    b.para("Kunci: ص، خ")
    b.para("Arah: rtl")
    b.para("Grup: G2", space=10)

    # 15. Esai bahasa Arab
    b.para("15. [esai] اُكْتُبْ ثَلَاثَ جُمَلٍ عَنْ مَدْرَسَتِكَ.", rtl=True)
    b.para("Arah: rtl")
    b.para("Poin: 5")
    return b.bytes()


# ---------------------------------------------------------------- template khusus Bahasa Arab

# Petunjuk ringkas untuk guru Bahasa Arab: tanpa rumus agar tidak membingungkan.
GUIDE_ARABIC = [
    ("١. Pertanyaan", "Awali setiap soal dengan nomor: angka Arab (١. ٢. ٣.) atau 1. 2. 3. Penomoran otomatis "
                      "Word juga boleh. Nomor bersambung di semua bagian."),
    ("أ. ب. ج. د.", "Pilihan jawaban, satu per baris. Boleh juga A. B. C. D."),
    ("Kunci: ب", "Jawaban benar: huruf Arab (أ ب ج د) atau Latin (A B C D). Lebih dari satu kunci "
                 "dipisah koma, boleh koma Arab: Kunci: أ، ج"),
    ("Arah: rtl", "Tulis di bawah soal yang SELURUHNYA berbahasa Arab (tampil kanan-ke-kiri). "
                  "Soal campuran Indonesia + Arab tidak perlu baris ini."),
    ("Judul bagian", "Judul seperti «أ. اِخْتَرِ ...» dan «A. Pilihlah ...» memakai gaya Heading (Judul) dan "
                     "TIDAK ikut diimpor. Untuk bagian baru, salin judul contoh lalu ubah tulisannya."),
    ("Gambar di samping soal", "Pakai tabel tanpa garis seperti contoh: soal + pilihan di kolom kanan, gambar di "
                               "kolom kiri (Insert > Pictures). Gambar itu menjadi gambar soal."),
    ("Pilihan 2 kolom", "Boleh: tabel kecil 2 kolom, kolom kanan أ ب, kolom kiri ج د (lihat soal ٢)."),
    ("[esai] [pg kompleks] [kategori] [isian]",
     "Jenis soal, ditulis setelah nomor. Tanpa penanda = pilihan ganda."),
    ("Stimulus: ...", "Bacaan (نَصّ) untuk soal sesudahnya. Beberapa soal satu bacaan: beri Grup: G1."),
    ("Label: صَحِيحٌ / خَطَأٌ", "Label soal kategori. Kuncinya huruf awal label: Kunci: ص، خ"),
    ("[[jawaban]]", "Soal isian: jawaban benar di dalam kurung siku ganda; jawaban lain yang juga benar "
                    "dipisah garis tegak: [[جواب|جواب آخر]]."),
    ("Poin: 5", "Opsional. Bawaan: PG 1 poin, esai 5 poin."),
    ("Harakat", "Ketik atau salin teks Arab berharakat langsung; harakat disimpan apa adanya."),
    ("Jawaban siswa", "Soal esai boleh dijawab siswa dengan tulisan Arab (papan ketik Arab di HP/komputer)."),
]  # fmt: skip

BLACK = RGBColor(0, 0, 0)


def _arabic_picture(kind):
    """Gambar sederhana buatan sendiri (bukan dari buku lain) untuk contoh soal bergambar."""
    image, draw, _ = _canvas(240, 240)
    if kind == "book":
        draw.polygon([(30, 70), (120, 90), (120, 200), (30, 180)], fill="#2E7D4F", outline="black")
        draw.polygon([(120, 90), (210, 70), (210, 180), (120, 200)], fill="#3E9D63", outline="black")
        for y in (110, 130, 150):
            draw.line([(45, y - 10), (105, y + 3)], fill="white", width=3)
            draw.line([(135, y + 3), (195, y - 10)], fill="white", width=3)
    elif kind == "pencil":
        draw.polygon([(40, 150), (160, 30), (200, 70), (80, 190)], fill="#F2B632", outline="black")
        draw.polygon([(40, 150), (80, 190), (20, 215)], fill="#F5DEB3", outline="black")
        draw.polygon([(26, 196), (36, 206), (20, 215)], fill="black")
        draw.polygon([(160, 30), (200, 70), (215, 55), (175, 15)], fill="#E57373", outline="black")
    else:  # house
        draw.polygon([(30, 115), (120, 35), (210, 115)], fill="#C0504D", outline="black")
        draw.rectangle([50, 115, 190, 210], fill="#F4E3C1", outline="black")
        draw.rectangle([105, 150, 140, 210], fill="#8B5A2B", outline="black")
        draw.rectangle([65, 135, 92, 162], fill="#9CC9E8", outline="black")
        draw.rectangle([152, 135, 179, 162], fill="#9CC9E8", outline="black")
    return _png(image)


def _style_headings(document):
    """Heading 1 = judul bagian Arab (besar, tebal), Heading 2 = terjemahan Indonesia (miring). Hitam."""
    for name, size, size_cs, italic in (("Heading 1", 13, 36, False), ("Heading 2", 11, 28, True)):
        style = document.styles[name]
        style.font.color.rgb = BLACK
        style.font.size = Pt(size)
        style.font.bold = not italic
        style.font.italic = italic
        style.font.name = "Arial"
        style.paragraph_format.space_before = Pt(10 if not italic else 0)
        style.paragraph_format.space_after = Pt(4)
        rpr = style.element.get_or_add_rPr()
        rpr.rFonts.set(qn("w:cs"), "Traditional Arabic")
        size_el = OxmlElement("w:szCs")
        size_el.set(qn("w:val"), str(size_cs))
        rpr.append(size_el)


def _layout_table(container, cols, widths):
    """Tabel tata letak tanpa garis, kanan-ke-kiri (sel pertama tampil paling kanan)."""
    table = container.add_table(rows=1, cols=cols)
    tbl_pr = table._tbl.tblPr
    bidi = OxmlElement("w:bidiVisual")
    style = tbl_pr.find(qn("w:tblStyle"))
    # Urutan elemen tblPr wajib sesuai skema (bidiVisual sebelum tblW), kalau tidak Word menolak file.
    tbl_pr.insert(list(tbl_pr).index(style) + 1 if style is not None else 0, bidi)
    for cell, width in zip(table.rows[0].cells, widths):
        cell.width = Cm(width)
    return table


def _drop_first_empty(cell):
    """Sel baru selalu berisi satu paragraf kosong; dibuang agar baris pertama sel = nomor soal."""
    first = cell.paragraphs[0]
    if not first.text and len(cell._tc.findall(qn("w:p"))) > 1:
        first._p.getparent().remove(first._p)


def build_arabic_word_template(school_name=""):
    b = Builder()
    _style_headings(b.document)
    b.para("Template Soal Bahasa Arab (Word)", bold=True, size=18, color=GREEN, space=0)
    b.para(
        f"{school_name} - " if school_name else "",
        "Isi soal di bawah baris MULAI SOAL, simpan sebagai .docx, lalu unggah di menu Impor Soal > "
        "Unggah Word. Gambar ikut terbaca otomatis.",
        color=GREY,
        space=8,
    )
    b.para("Petunjuk singkat", bold=True, size=13)
    b.table([("Tulis", "Keterangan")] + GUIDE_ARABIC, widths=[4.5, 12.5], header_color=GREEN)
    b.para("", space=6)
    b.para(
        "Semua teks di atas baris MULAI SOAL tidak dibaca (boleh dibiarkan). Baris abu-abu kecil (Kunci, Arah, "
        "Grup, Poin) wajib ada untuk impor. Contoh di bawah sudah lolos impor; ganti dengan soal Anda.",
        color=GREY,
        space=8,
    )
    b.para(START_LINE, bold=True, color=GREEN, space=10)

    def heading(arabic, indonesian):
        b.para(arabic, rtl=True, style="Heading 1")
        b.para(indonesian, style="Heading 2")

    def meta(*lines, container=None):
        for line in lines:
            b.para(line, color=GREY, size=9, space=0, container=container)

    def picture_question(number, text, kind, choices, key, two_columns=False):
        table = _layout_table(b.document, 2, [11.5, 5.5])
        question, picture = table.rows[0].cells
        b.para(f"{number}. {text}", rtl=True, container=question, space=4)
        if two_columns:
            inner = _layout_table(question, 2, [4.5, 4.5])
            right, left = inner.rows[0].cells
            for cell, pairs in ((right, choices[:2]), (left, choices[2:])):
                for letter, value in pairs:
                    b.para(f"{letter}. {value}", rtl=True, container=cell)
                _drop_first_empty(cell)
        else:
            for letter, value in choices:
                b.para(f"{letter}. {value}", rtl=True, container=question)
        meta(f"Kunci: {key}", "Arah: rtl", container=question)
        _drop_first_empty(question)
        picture.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        picture.paragraphs[0].add_run().add_picture(_arabic_picture(kind), width=Cm(3.2))
        b.para("", space=4)

    # ---- أ. Pilihan ganda bergambar
    heading(
        "أ. اِخْتَرِ الْجَوَابَ الصَّحِيْحَ مِنْ أ، ب، ج، أَوْ د!",
        "A. Pilihlah jawaban yang benar (a, b, c, atau d)!",
    )
    picture_question(
        "١",
        "مَا هٰذَا؟ هٰذَا ...",
        "book",
        list(zip("أبجد", ["كِتَابٌ", "قَلَمٌ", "بَيْتٌ", "بَابٌ"])),
        "أ",
    )
    picture_question(
        "٢",
        "مَا ذٰلِكَ؟ ... قَلَمٌ.",
        "pencil",
        list(zip("أبجد", ["هٰذِهِ", "تِلْكَ", "هٰذَا", "ذٰلِكَ"])),
        "د",
        two_columns=True,
    )
    picture_question(
        "٣",
        "هَلْ هٰذَا بَيْتٌ؟ نَعَمْ، ... بَيْتٌ.",
        "house",
        list(zip("أبجد", ["تِلْكَ", "هٰذَا", "هٰذِهِ", "ذٰلِكَ"])),
        "ب",
    )
    # Soal campuran Indonesia + Arab: arah otomatis, tanpa "Arah: rtl".
    b.para("٤. Arti kata «الْمَدْرَسَةُ» dalam bahasa Indonesia adalah ...")
    for letter, value in zip("ABCD", ["Sekolah", "Masjid", "Rumah", "Pasar"]):
        b.para(f"{letter}. {value}")
    meta("Kunci: A")

    # ---- ب. Bacaan
    heading(
        "ب. اِقْرَأِ النَّصَّ التَّالِيَ ثُمَّ أَجِبْ عَنِ الْأَسْئِلَةِ!",
        "B. Bacalah teks berikut, kemudian jawablah pertanyaannya!",
    )
    b.para(
        "Stimulus: ",
        "ذَهَبَ أَحْمَدُ إِلَى الْمَدْرَسَةِ صَبَاحًا، وَقَرَأَ الْكِتَابَ فِي الْفَصْلِ، "
        "ثُمَّ رَجَعَ إِلَى الْبَيْتِ ظُهْرًا.",
        rtl=True,
        space=6,
    )
    b.para("٥. مَتَى رَجَعَ أَحْمَدُ إِلَى الْبَيْتِ؟", rtl=True)
    for letter, value in zip("أبجد", ["صَبَاحًا", "ظُهْرًا", "مَسَاءً", "لَيْلًا"]):
        b.para(f"{letter}. {value}", rtl=True)
    meta("Kunci: ب", "Arah: rtl", "Grup: G1")
    b.para("٦. [kategori] حَدِّدْ صِحَّةَ الْعِبَارَاتِ التَّالِيَةِ.", rtl=True)
    b.para("أ. قَرَأَ أَحْمَدُ الْكِتَابَ فِي الْفَصْلِ.", rtl=True)
    b.para("ب. ذَهَبَ أَحْمَدُ إِلَى السُّوْقِ.", rtl=True)
    meta("Label: صَحِيحٌ / خَطَأٌ", "Kunci: ص، خ", "Arah: rtl", "Grup: G1")

    # ---- ج. Pilihan ganda kompleks
    heading(
        "ج. اِخْتَرِ الْأَجْوِبَةَ الصَّحِيْحَةَ (أَكْثَرَ مِنْ جَوَابٍ وَاحِدٍ)!",
        "C. Pilihlah semua jawaban yang benar (lebih dari satu)!",
    )
    b.para("٧. [pg kompleks] اِخْتَرِ الْكَلِمَاتِ الَّتِي هِيَ اِسْمٌ.", rtl=True)
    for letter, value in zip("أبجد", ["كِتَابٌ", "ذَهَبَ", "قَلَمٌ", "فِي"]):
        b.para(f"{letter}. {value}", rtl=True)
    meta("Kunci: أ، ج", "Arah: rtl")

    # ---- د. Isian
    heading("د. أَكْمِلِ الْجُمْلَةَ التَّالِيَةَ!", "D. Lengkapilah kalimat berikut!")
    b.para("٨. [isian] أَنَا [[طَالِبٌ|تِلْمِيْذٌ]] فِي الْمَدْرَسَةِ.", rtl=True)
    meta("Arah: rtl")

    # ---- هـ. Esai
    heading("هـ. أَجِبْ عَنِ الْأَسْئِلَةِ التَّالِيَةِ!", "E. Jawablah pertanyaan berikut!")
    # Perintah bahasa Indonesia, siswa menjawab dengan tulisan Arab.
    b.para("٩. [esai] Terjemahkan ke dalam bahasa Arab: «Saya pergi ke sekolah setiap pagi.»")
    meta("Poin: 5")
    b.para("١٠. [esai] اُكْتُبْ ثَلَاثَ جُمَلٍ عَنْ مَدْرَسَتِكَ.", rtl=True)
    meta("Arah: rtl", "Poin: 5")
    return b.bytes()
