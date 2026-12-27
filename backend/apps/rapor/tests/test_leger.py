import io
import os
from datetime import date
from pathlib import Path
from unittest import skipUnless

from django.urls import reverse
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from .. import leger, services
from ..models import ClassMember, DescriptionBank, Predicate, ReportGrade, Student, SubjectGroup
from .helpers import RaporFixture

SAMPLE_DIR = os.environ.get("RAPOR_SAMPLE_DIR", "")


class LegerFixture(RaporFixture):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.term.report_date = date(2026, 7, 8)
        self.term.save()

    def subjects(self, layout):
        """layout: [(nama kelompok, [kode leger, ...])] -> daftar kurikulum berurutan."""
        result = []
        for group_order, (group_name, codes) in enumerate(layout, start=1):
            group = SubjectGroup.objects.create(school=self.school, name=group_name, order=10 + group_order)
            for order, code in enumerate(codes, start=1):
                subject_code = "".join(ch for ch in code if ch.isalnum())
                curriculum = self.make_curriculum(subject_code, code, group=group, order=order)
                curriculum.leger_code = code
                curriculum.save()
                result.append(curriculum)
        return result

    def students(self, names):
        result = []
        for number, name in enumerate(names, start=1):
            student = Student.objects.create(school=self.school, full_name=name, nis=str(number))
            ClassMember.objects.create(
                school=self.school, class_group=self.group, student=student, number=number
            )
            result.append(student)
        return result

    def grade(self, student, curriculum, score):
        ReportGrade.objects.create(
            school=self.school, student=student, curriculum=curriculum, term=self.term, class_group=self.group,
            score=score, source="manual",
        )  # fmt: skip

    def export(self):
        self.client.force_authenticate(self.admin)
        res = self.client.get(reverse("rpt-leger-export"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200)
        return load_workbook(io.BytesIO(res.content)).active


class LegerTests(LegerFixture, APITestCase):
    def setUp(self):
        super().setUp()
        self.pai, self.mtk, self.mp = self.subjects(
            [
                ("Mata Pelajaran Umum", ["PAI"]),
                ("Mata Pelajaran Kejuruan", ["MTK"]),
                ("Mata Pelajaran Pilihan", ["MP"]),
            ]
        )
        self.ani, self.budi = self.students(["Ani", "Budi"])
        self.grade(self.ani, self.pai, 95)
        self.grade(self.ani, self.mtk, 77)
        self.grade(self.ani, self.mp, 80)  # rata-rata 84
        self.grade(self.budi, self.pai, 79)
        self.grade(self.budi, self.mtk, 80)  # rata-rata 79,5 -> "Sangat Baik" seperti rumus >79 leger lama
        good = Predicate.objects.get(school=self.school, name="Sangat Baik")
        DescriptionBank.objects.create(
            school=self.school, program=self.program, semester_number=2, curriculum=None, predicate=good, academic_year=self.term.academic_year,
            text="Kokurikuler sangat baik.",
        )  # fmt: skip
        DescriptionBank.objects.create(
            school=self.school, program=self.program, semester_number=2, curriculum=self.pai, predicate=good,
            text="PAI sangat baik.",
        )  # fmt: skip

    def test_screen_data(self):
        self.client.force_authenticate(self.wali)
        res = self.client.get(reverse("rpt-leger"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([g["name"] for g in res.data["groups"]][:1], ["Mata Pelajaran Umum"])
        rows = {r["full_name"]: r for r in res.data["students"]}
        self.assertEqual(rows["Ani"]["average"], 84)
        self.assertEqual(rows["Budi"]["average"], 79.5)
        self.assertEqual(rows["Budi"]["co_curricular"], "Kokurikuler sangat baik.")
        self.assertEqual(rows["Ani"]["cells"][str(self.pai.pk)]["description"], "PAI sangat baik.")

    def test_export_layout(self):
        sheet = self.export()
        self.assertEqual(sheet.title, "LEGER SMT 2")
        self.assertEqual([sheet[f"{c}{r}"].value for c, r in (("A", 1), ("C", 2), ("C", 3), ("C", 4), ("C", 5), ("C", 6))],
                         ["LEGER RAPOR", "X-RPL", "E", 2, "2025/2026", "8 Juli 2026"])  # fmt: skip
        top = [c.value for c in sheet[8]]
        sub = [c.value for c in sheet[9]]
        self.assertEqual(top[:3] + top[8:11], ["NO", "NAMA LENGKAP", "MATA PELAJARAN UMUM", "NILAI RATA-RATA",
                                                "KOKURIKULER", "EKSTRAKURIKULER"])  # fmt: skip
        self.assertEqual(
            sub[2:8], ["PAI", "CAPAIAN KOMPETENSI", "MTK", "CAPAIAN KOMPETENSI", "MP", "CAPAIAN KOMPETENSI"]
        )
        self.assertEqual(sub[10:16], ["EKSTRA", "NILAI", "KETERANGAN", "S", "I", "A"])
        self.assertEqual(top[-1], "CATATAN WALI KELAS")
        merged = {str(m) for m in sheet.merged_cells.ranges}
        self.assertTrue({"A8:A9", "B8:B9", "C8:D8", "I8:I9", "K8:M8", "N8:P8", "Q8:Q9"} <= merged)
        self.assertEqual(
            (sheet["I11"].value, sheet["I11"].number_format, sheet["I12"].value), (84, "0", 79.5)
        )
        self.assertEqual(sheet["J12"].value, "Kokurikuler sangat baik.")
        self.assertEqual(sheet.freeze_panes, "C11")

    def test_access(self):
        self.client.force_authenticate(self.guru)
        res = self.client.get(reverse("rpt-leger"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 403)


@skipUnless(
    SAMPLE_DIR and Path(SAMPLE_DIR).is_dir(), "Set RAPOR_SAMPLE_DIR ke folder file contoh (tidak di-commit)."
)
class RealLegerTests(LegerFixture, APITestCase):
    """Bandingkan ekspor dengan sheet LEGER SMT 2 asli: nilai diambil dari file itu, kurikulum dibentuk dari
    judulnya, lalu judul kolom, sel gabungan judul, dan NILAI RATA-RATA tiap siswa harus sama."""

    def test_matches_original(self):
        path = next(Path(SAMPLE_DIR).glob("*RAPOR*.xlsx"))
        original = load_workbook(path, data_only=True)["LEGER SMT 2"]
        top = [c.value for c in original[8]]
        sub = [c.value for c in original[9]]
        last = top.index("CATATAN WALI KELAS") + 1
        layout, group = [], None
        for index in range(2, top.index("NILAI RATA-RATA"), 2):
            if top[index]:
                group = top[index]
                layout.append((group.title(), []))
            layout[-1][1].append(sub[index])
        curricula = self.subjects(layout)
        rows = [r for r in range(11, original.max_row + 1) if original.cell(r, 2).value]
        people = self.students([original.cell(r, 2).value for r in rows])
        for row, student in zip(rows, people):
            for offset, curriculum in enumerate(curricula):
                value = original.cell(row, 3 + offset * 2).value
                if isinstance(value, (int, float)):
                    self.grade(student, curriculum, int(value))
        sheet = self.export()
        self.assertEqual([c.value for c in sheet[8]][:last], top[:last])
        self.assertEqual([c.value for c in sheet[9]][:last], sub[:last])
        header_merges = lambda ws: {str(m) for m in ws.merged_cells.ranges if m.min_row >= 8}  # noqa: E731
        self.assertEqual(header_merges(sheet), header_merges(original))
        average_column = top.index("NILAI RATA-RATA") + 1
        for offset, row in enumerate(rows):
            self.assertEqual(sheet.cell(11 + offset, 2).value, original.cell(row, 2).value)
            self.assertAlmostEqual(
                sheet.cell(11 + offset, average_column).value,
                original.cell(row, average_column).value,
                places=7,
            )
        self.assertEqual(leger.long_date(date(2026, 7, 8)), original["C6"].value)
