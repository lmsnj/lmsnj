"""Unduhan Word (.docx) satu paket Bank Soal.

Isinya memakai format yang sama dengan template impor Word (question_word_template.py): nomor soal,
penanda jenis ([esai], [pg kompleks], ...), pilihan A. B. C., baris Kunci/Poin/Grup/Label/Arah, dan gambar
sisipan. Jadi file versi BERKUNCI bisa langsung diimpor lagi lewat Impor Soal > Unggah Word (ada test).
Rumus tetap ditulis LaTeX $...$ (format yang juga dibaca impor). Ringkasan analisis butir ditaruh di atas
baris MULAI SOAL sehingga tidak ikut terbaca saat impor.

Versi TANPA kunci (`show_key=False`) untuk dibagikan ke siswa saat pembahasan: tanpa baris Kunci,
jawaban isian/seret diganti titik-titik, pasangan jodohkan ditulis terpisah kiri & kanan.
"""

import io
import re

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from PIL import Image

from . import interactive
from .item_analysis import VERDICT_LABELS
from .models import ImageSlot, QuestionKind, TextDirection
from .question_bank import LEVEL_LABELS, import_fields
from .question_word_template import GREEN, GREY, START_LINE, Builder

KIND_TAGS = {
    QuestionKind.MULTIPLE: "[pg kompleks] ",
    QuestionKind.CATEGORY: "[kategori] ",
    QuestionKind.ESSAY: "[esai] ",
    QuestionKind.FILL_BLANK: "[isian] ",
    QuestionKind.DRAG_DROP: "[seret] ",
    QuestionKind.MATCHING: "[jodohkan] ",
}
LETTERS = "ABCDE"
IMAGE_WIDTH_CM = {ImageSlot.STIMULUS: 9, ImageSlot.QUESTION: 8, ImageSlot.CHOICE: 4}


def _image(question, slot, index=0):
    """Buffer gambar soal pada letak itu (None jika tidak ada / file hilang)."""
    for image in question.images.all():
        if image.slot == slot and (slot != ImageSlot.CHOICE or image.index == index):
            # Diubah ke PNG: Word tidak bisa menyisipkan WEBP (format gambar soal yang juga diizinkan).
            try:
                with image.file.open("rb") as handle, Image.open(handle) as picture:
                    buffer = io.BytesIO()
                    picture.convert("RGBA" if "A" in picture.getbands() else "RGB").save(buffer, "PNG")
            except (OSError, ValueError):
                return None  # file hilang / rusak: soal tetap ditulis tanpa gambar
            buffer.seek(0)
            return ("image", buffer, IMAGE_WIDTH_CM[slot])
    return None


def _lines(text):
    return [line for line in str(text or "").replace("\r\n", "\n").split("\n")]


def _blank_gaps(template):
    """'Ibu kota [[Jakarta]]' -> 'Ibu kota ..........' (versi siswa tanpa kunci)."""
    return interactive.GAP_RE.sub("..........", template)


class _Writer:
    def __init__(self, show_key):
        self.b = Builder()
        self.show_key = show_key
        self.group_names = {}

    def para(self, *parts, rtl=False, **options):
        return self.b.para(*parts, rtl=rtl, **options)

    def group_label(self, group):
        """Nama grup di file dibuat rapi (G1, G2, ...) tetapi soal satu grup tetap satu grup."""
        if group not in self.group_names:
            self.group_names[group] = f"G{len(self.group_names) + 1}"
        return self.group_names[group]

    def question(self, number, question):
        rtl = question.text_direction == TextDirection.RTL
        fields = import_fields(question)
        if question.stimulus or any(i.slot == ImageSlot.STIMULUS for i in question.images.all()):
            lines = _lines(question.stimulus) or [""]
            self.para("Stimulus: " + lines[0], rtl=rtl)
            for line in lines[1:]:
                self.para(line, rtl=rtl)
            if image := _image(question, ImageSlot.STIMULUS):
                self.para(image)

        text = fields["text"]
        if not self.show_key and question.kind in (QuestionKind.FILL_BLANK, QuestionKind.DRAG_DROP):
            text = _blank_gaps(text)
        lines = _lines(text) or [""]
        self.para(f"{number}. {KIND_TAGS.get(question.kind, '')}{lines[0]}", rtl=rtl)
        for line in lines[1:]:
            self.para(line, rtl=rtl)
        if image := _image(question, ImageSlot.QUESTION):
            self.para(image)

        choices = fields["choices"]
        if question.kind == QuestionKind.MATCHING and not self.show_key:
            # Tanpa kunci: kiri & kanan ditulis terpisah (kanan diurutkan abjad agar tidak membocorkan).
            lefts = [c.split("=", 1)[0].strip() for c in choices if not c.startswith("=")]
            rights = sorted(c.split("=", 1)[1].strip() for c in choices)
            self.para("Kiri: " + "; ".join(lefts))
            self.para("Kanan: " + "; ".join(rights))
            choices = []
        for index, choice in enumerate(choices[: len(LETTERS)]):
            parts = [f"{LETTERS[index]}. {' '.join(_lines(choice))}"]
            if image := _image(question, ImageSlot.CHOICE, index):
                parts += [" ", image]
            self.para(*parts, rtl=rtl)

        meta = []
        if self.show_key and fields["key"]:
            meta.append(f"Kunci: {fields['key']}")
        if fields["labels"]:
            meta.append(f"Label: {fields['labels']}")
        meta.append(f"Poin: {fields['points']}")
        if fields["scoring"] == "semua":
            meta.append("Mode skor: semua")
        if question.group:
            meta.append(f"Grup: {self.group_label(question.group)}")
        if rtl:
            meta.append("Arah: rtl")
        elif question.text_direction == TextDirection.LTR:
            meta.append("Arah: ltr")
        for index, line in enumerate(meta):
            self.para(line, color=GREY, space=10 if index == len(meta) - 1 else 2)


def package_docx(detail, questions, show_key=True):
    """`detail` = question_bank.package_detail, `questions` = objek Question urut nomor (dengan gambar)."""
    writer = _Writer(show_key)
    b = writer.b
    title = b.para(
        f"{detail['subject']['name']} - {detail['title']}", bold=True, size=16, color=GREEN, space=0
    )
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    b.para(
        f"Tahun ajaran {detail['academic_year']} · Kelas {', '.join(c['name'] for c in detail['classrooms'])} · "
        f"Guru {', '.join(detail['teachers'])}",
        color=GREY,
        space=6,
    )
    if show_key:
        b.para(
            "Berisi kunci jawaban (RAHASIA). File ini bisa diimpor lagi ke asesmen lain: Impor Soal > Unggah Word. "
            "Soal video interaktif tidak ikut.",
            color=GREY,
            space=8,
        )
        limits = detail["thresholds"]
        b.para(
            f"Analisis butir ({detail['respondents']} siswa, pengerjaan pertama): P = kesukaran 0-100, "
            f"sulit < {limits['hard']}, mudah > {limits['easy']}; daya beda < {limits['discrimination']} = "
            "perlu ditinjau.",
            size=10,
            space=4,
        )
        summary = detail["reliability"]
        if summary["alpha"] is not None:
            b.para(
                f"Reliabilitas paket (Cronbach alpha / KR-20): {summary['alpha']} ({summary['reliability_level']}), "
                f"SEM {summary['sem']} poin skala 100. Rekomendasi: {summary['verdicts']['keep']} pakai lagi, "
                f"{summary['verdicts']['revise']} perbaiki, {summary['verdicts']['replace']} ganti / cek kunci.",
                size=10,
                space=4,
            )
        rows = [("No", "Tingkat", "P", "Daya beda", "r", "Rekomendasi")]
        for item in detail["questions"]:
            stats = item["analysis"]
            rows.append(
                (
                    str(item["number"]),
                    LEVEL_LABELS.get(stats["level"], "-"),
                    "-" if stats["p"] is None else str(stats["p"]),
                    "-" if stats["discrimination"] is None else str(stats["discrimination"]),
                    "-" if stats["r"] is None else str(stats["r"]),
                    VERDICT_LABELS.get(stats["verdict"], "-"),
                )
            )
        b.table(rows, widths=[1.2, 2.2, 1.6, 2.2, 1.6, 3.9], header_color=GREEN)
        b.para("", space=6)
        b.para(START_LINE, bold=True, color=GREEN, space=10)
    else:
        b.para("Nama: ............................   Kelas: ..........", space=10)

    number = 0
    for question in questions:
        if question.kind == QuestionKind.INTERACTIVE_VIDEO:
            continue  # tidak bisa ditulis di Word
        number += 1
        writer.question(number, question)
    for paragraph in b.document.paragraphs:
        for run in paragraph.runs:
            if run.font.size is None:
                run.font.size = Pt(11)
    return b.bytes()


def safe_filename(text):
    return re.sub(r'[\\/:*?"<>|]+', "", text).strip()[:120]
