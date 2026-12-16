"""Impor soal dari file Word (.docx): rumus Word (OMML) -> LaTeX, gambar sisipan, penomoran otomatis."""

import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from lxml import etree
from rest_framework import status

from .models import QuestionImage
from .omml import omml_to_latex
from .question_word_template import START_LINE, add_math, cases, frac, integral, matrix, paren, r, sqrt, sup
from .tests import AssessmentTestBase

TEMP_MEDIA = tempfile.mkdtemp()


def latex(xml):
    return omml_to_latex(etree.fromstring(f'<m:oMath {nsdecls("m", "w")}>{xml}</m:oMath>'))


def png(color="red"):
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), color).save(buffer, "PNG")
    buffer.seek(0)
    return buffer


class OmmlToLatexTests(SimpleTestCase):
    def test_common_structures(self):
        self.assertEqual(latex(frac(1, 2)), r"\frac{1}{2}")
        self.assertEqual(latex(sup("x", 2) + r("+") + sqrt(16)), r"x^{2}+\sqrt{16}")
        self.assertEqual(latex(integral(0, 2, r("x dx"))), r"\int_{0}^{2} x dx")
        self.assertEqual(
            latex(paren(matrix([[1, 2], [3, 4]]))), r"\begin{pmatrix} 1 & 2 \\ 3 & 4 \end{pmatrix}"
        )
        self.assertEqual(
            latex(paren(matrix([["a", "b"], ["c", "d"]]), "|", "|")),
            r"\begin{vmatrix} a & b \\ c & d \end{vmatrix}",
        )
        self.assertEqual(latex(cases([r("x+y=5"), r("x-y=1")])), r"\begin{cases} x+y=5 \\ x-y=1 \end{cases}")

    def test_cube_root_sum_and_function(self):
        cube = "<m:rad><m:deg>" + r(3) + "</m:deg><m:e>" + r(27) + "</m:e></m:rad>"
        self.assertEqual(latex(cube), r"\sqrt[3]{27}")
        sigma = ('<m:nary><m:naryPr><m:chr m:val="∑"/></m:naryPr><m:sub>' + r("i=1") + "</m:sub><m:sup>"
                 + r("n") + "</m:sup><m:e>" + r("i") + "</m:e></m:nary>")  # fmt: skip
        self.assertEqual(latex(sigma), r"\sum_{i=1}^{n} i")
        sine = "<m:func><m:fName>" + r("sin") + "</m:fName><m:e>" + r("x") + "</m:e></m:func>"
        self.assertEqual(latex(sine), r"\sin x")
        limit = ("<m:func><m:fName><m:limLow><m:e>" + r("lim") + "</m:e><m:lim>" + r("x→0")
                 + "</m:lim></m:limLow></m:fName><m:e>" + r("x") + "</m:e></m:func>")  # fmt: skip
        self.assertEqual(latex(limit), r"\lim_{x\to0} x")

    def test_symbols_and_decimal_comma(self):
        self.assertEqual(latex(r("α+β=90°")), r"\alpha+\beta=90^{\circ}")
        self.assertEqual(latex(r("x≤3, 2,5×4")), r"x\le3, 2{,}5\times4")
        self.assertEqual(latex(r("50%")), r"50\%")
        vec = '<m:acc><m:accPr><m:chr m:val="⃗"/></m:accPr><m:e>' + r("AB") + "</m:e></m:acc>"
        self.assertEqual(latex(vec), r"\vec{AB}")


def docx_file(build, name="soal.docx"):
    document = Document()
    build(document)
    buffer = io.BytesIO()
    document.save(buffer)
    return SimpleUploadedFile(name, buffer.getvalue())


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class WordImportTests(AssessmentTestBase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        super().setUp()
        self.assessment = self.make_assessment(published=False)
        self.url = reverse("assessment-import-questions", args=[self.assessment.id])
        self.client.force_authenticate(self.teacher)

    def upload(self, file, dry_run=False):
        return self.client.post(
            self.url, {"mode": "word", "file": file, "dry_run": str(dry_run).lower()}, format="multipart"
        )

    def imported(self):
        return list(self.assessment.questions.order_by("order")[2:])  # 2 soal pertama dari make_assessment

    def test_template_examples_import_with_formulas_and_images(self):
        res = self.client.get(reverse("assessment-question-template-word"))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("wordprocessingml", res["Content-Type"])
        res = self.upload(SimpleUploadedFile("template.docx", res.content))
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        questions = self.imported()
        self.assertEqual(len(questions), 15)
        self.assertEqual(questions[0].text, r"Nilai dari $\frac{1}{2}+\frac{1}{4}$ adalah ...")
        self.assertEqual(questions[0].choices[0], r"$\frac{3}{4}$")
        self.assertIn(r"\begin{pmatrix} 2 & 1 \\ 3 & 4 \end{pmatrix}", questions[4].text)
        self.assertIn(r"$$\begin{cases} x+y=5 \\ 2x-y=1 \end{cases}$$", questions[6].text)
        self.assertEqual(questions[7].correct_choices, [0, 1, 3])
        self.assertIn("| Nama | Nilai |", questions[8].stimulus)
        # Gambar soal no. 3 + tiga gambar pilihan no. 6 tersimpan tanpa ZIP.
        self.assertEqual(QuestionImage.objects.filter(question=questions[2], slot="question").count(), 1)
        self.assertEqual(QuestionImage.objects.filter(question=questions[5], slot="choice").count(), 3)
        # Contoh bahasa Arab: harakat utuh, pilihan & kunci huruf Arab, kategori berlabel Arab (kunci "ص، خ").
        mixed, arabic, category, essay = questions[11:15]
        self.assertEqual(
            (mixed.text, mixed.text_direction),
            ("Arti kata «الْكِتَابُ» dalam bahasa Indonesia adalah ...", "auto"),
        )
        self.assertEqual(arabic.text, "إِلَى أَيْنَ ذَهَبَ أَحْمَدُ؟")
        self.assertEqual(
            arabic.stimulus,
            "ذَهَبَ أَحْمَدُ إِلَى الْمَدْرَسَةِ صَبَاحًا، وَقَرَأَ الْكِتَابَ فِي الْفَصْلِ.",
        )
        self.assertEqual(arabic.choices[1], "إِلَى السُّوْقِ")
        self.assertEqual((arabic.correct_choice, arabic.text_direction, arabic.group), (0, "rtl", "G2"))
        self.assertEqual(category.category_labels, ["صَحِيحٌ", "خَطَأٌ"])
        self.assertEqual(
            (category.correct_choices, category.group, category.text_direction), ([0, 1], "G2", "rtl")
        )
        self.assertEqual((essay.kind, essay.text_direction, essay.points), ("essay", "rtl", 5))

    def test_arabic_template_examples_import(self):
        res = self.client.get(reverse("assessment-question-template-word"), {"jenis": "arab"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("Bahasa Arab", res["Content-Disposition"])
        res = self.upload(SimpleUploadedFile("arab.docx", res.content))
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        questions = self.imported()
        # Judul bagian (gaya Heading) tidak terbaca sebagai soal/pilihan.
        self.assertEqual(len(questions), 10)
        book, pencil, house, mixed, reading, category, multiple, blank, translate, essay = questions
        self.assertEqual(book.text, "مَا هٰذَا؟ هٰذَا ...")
        self.assertEqual((book.choices, book.correct_choice), (["كِتَابٌ", "قَلَمٌ", "بَيْتٌ", "بَابٌ"], 0))
        # Pilihan dua kolom (kanan أ ب, kiri ج د) tetap berurutan.
        self.assertEqual(
            (pencil.choices, pencil.correct_choice), (["هٰذِهِ", "تِلْكَ", "هٰذَا", "ذٰلِكَ"], 3)
        )
        self.assertEqual((house.correct_choice, house.text_direction), (1, "rtl"))
        # Gambar di kolom samping = gambar soal (bukan gambar pilihan د).
        for question in (book, pencil, house):
            self.assertEqual(question.images.filter(slot="question").count(), 1)
            self.assertFalse(question.images.filter(slot="choice").exists())
        self.assertEqual((mixed.correct_choice, mixed.text_direction), (0, "auto"))
        self.assertIn("رَجَعَ إِلَى الْبَيْتِ ظُهْرًا", reading.stimulus)
        self.assertEqual((reading.correct_choice, reading.group), (1, "G1"))
        self.assertEqual(category.category_labels, ["صَحِيحٌ", "خَطَأٌ"])
        self.assertEqual((category.correct_choices, category.group), ([0, 1], "G1"))
        self.assertEqual((multiple.kind, multiple.correct_choices), ("multiple", [0, 2]))
        self.assertEqual((blank.kind, blank.text_direction), ("fill_blank", "rtl"))
        self.assertEqual((translate.kind, translate.text_direction, translate.points), ("essay", "auto", 5))
        self.assertEqual((essay.kind, essay.text_direction), ("essay", "rtl"))

    def test_heading_paragraphs_are_skipped(self):
        def build(document):
            document.add_paragraph("A. Pilihlah jawaban yang benar!", style="Heading 2")
            document.add_paragraph("1. Ibu kota Indonesia adalah ...")
            document.add_paragraph("A. Jakarta")
            document.add_paragraph("B. Bandung")
            document.add_paragraph("Kunci: A")
            document.add_paragraph("B. Jawablah pertanyaan berikut!", style="Heading 1")
            document.add_paragraph("2. [esai] Jelaskan ...")

        res = self.upload(docx_file(build))
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        first, second = self.imported()
        self.assertEqual(first.choices, ["Jakarta", "Bandung"])
        self.assertEqual(second.kind, "essay")

    def test_table_numbers_like_ip_address_are_not_question_numbers(self):
        # Sel "255.255.255.0" / "1.000 mikrodetik" dulu terbaca sebagai nomor soal "255." / "1."
        # sehingga tabel stimulus dipecah menjadi banyak soal palsu.
        def build(document):
            document.add_paragraph("Stimulus: Perhatikan tabel berikut.")
            table = document.add_table(rows=3, cols=2)
            for row, values in zip(
                table.rows,
                [
                    ("Mask", "Waktu"),
                    ("255.255.255.0", "1.000 mikrodetik"),
                    ("192.168.88.1", "2.000 mikrodetik"),
                ],
            ):
                for cell, value in zip(row.cells, values):
                    cell.text = value
            document.add_paragraph("1. Soal pertama")
            document.add_paragraph("A. 192.168.1.1")
            document.add_paragraph("B. 10.10.10.1")
            document.add_paragraph("Kunci: A")
            document.add_paragraph("Grup: G1")
            document.add_paragraph("2. [esai] Jelaskan ...")
            document.add_paragraph("Grup: G1")

        res = self.upload(docx_file(build))
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        first, second = self.imported()
        self.assertIn("| 255.255.255.0 | 1.000 mikrodetik |", first.stimulus)
        self.assertEqual(first.choices, ["192.168.1.1", "10.10.10.1"])
        self.assertEqual(second.kind, "essay")

    def test_auto_numbering_and_option_images(self):
        def build(document):
            document.add_paragraph("Ulangan Harian")  # judul sebelum soal diabaikan
            p = document.add_paragraph("Nilai dari ", style="List Number")
            add_math(p, frac(3, 4))
            document.add_paragraph("A. ").add_run().add_picture(png("red"))
            document.add_paragraph("B.")
            document.add_paragraph().add_run().add_picture(png("blue"))  # gambar di baris sendiri setelah B.
            document.add_paragraph("Kunci: B")
            p = document.add_paragraph("[esai] Sederhanakan", style="List Number")
            display = document.add_paragraph()
            add_math(display, sqrt(r("50")), display=True)

        res = self.upload(docx_file(build))
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        choice, essay = self.imported()
        self.assertEqual((choice.text, choice.correct_choice), (r"Nilai dari $\frac{3}{4}$", 1))
        self.assertEqual(QuestionImage.objects.filter(question=choice, slot="choice").count(), 2)
        self.assertEqual(essay.text, "Sederhanakan\n$$\\sqrt{50}$$")

    def test_text_before_start_marker_is_ignored(self):
        def build(document):
            document.add_paragraph("1. Petunjuk ini bukan soal.")
            document.add_paragraph("A. juga bukan pilihan")
            document.add_paragraph(START_LINE)
            document.add_paragraph("1. Soal pertama?")
            document.add_paragraph("A. Ya")
            document.add_paragraph("B. Tidak")
            document.add_paragraph("Kunci: A")

        res = self.upload(docx_file(build))
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual([q.text for q in self.imported()], ["Soal pertama?"])

    def test_two_column_choices_are_split(self):
        # Pilihan dua kolom dipisah TAB: dulu d & e menempel di a & b sehingga siswa hanya melihat 3 pilihan.
        def build(document):
            document.add_paragraph(
                "1. My nephew bought ... birthday party. On the day, ... lost a lovely dress."
            )
            document.add_paragraph("a. She, her\t\td. your, she")
            document.add_paragraph("b. His, him\t\te. He, him")
            document.add_paragraph("c. Her, She")
            document.add_paragraph("Kunci: C")
            document.add_paragraph("2. Which one is the correct formula of simple past tense?")
            document.add_paragraph("a. S + V2 + O\td. S + V1 + S/ES + O")
            document.add_paragraph("b. S + V1 + V2 + O\te. S + V2 + O + 3C")
            document.add_paragraph("c. S + V2 + 3C")
            document.add_paragraph("Kunci: D")

        res = self.upload(docx_file(build))
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        first, second = self.imported()
        self.assertEqual(first.choices, ["She, her", "His, him", "Her, She", "your, she", "He, him"])
        self.assertEqual(first.correct_choice, 2)
        self.assertEqual(second.choices[3], "S + V1 + S/ES + O")
        self.assertEqual(second.correct_choice, 3)

    def test_old_mathtype_object_is_reported(self):
        def build(document):
            p = document.add_paragraph("1. Hitung ")
            ole = parse_xml(
                f'<w:object {nsdecls("w")} xmlns:o="urn:schemas-microsoft-com:office:office">'
                '<o:OLEObject ProgID="Equation.DSMT4"/></w:object>'
            )
            p.add_run()._r.append(ole)
            document.add_paragraph("A. 1")
            document.add_paragraph("Kunci: A")

        res = self.upload(docx_file(build), dry_run=True)
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertIn("MathType", " ".join(res.data["rows"][0]["errors"]))

    def test_rejects_old_doc_and_non_word_files(self):
        res = self.upload(SimpleUploadedFile("soal.doc", b"lama"))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(".docx", str(res.data["file"]))
        res = self.upload(SimpleUploadedFile("soal.docx", b"bukan zip"))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_student_cannot_import(self):
        self.client.force_authenticate(self.student)
        res = self.upload(docx_file(lambda d: d.add_paragraph("1. Soal?")))
        self.assertIn(res.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))
