"""Unduhan nilai asesmen (Excel & CSV): hak akses dan isi file sama dengan rekap di layar."""

import io

from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from .models import Answer, Attempt
from .tests import AssessmentTestBase


class ResultsExportTests(AssessmentTestBase):
    def setUp(self):
        super().setUp()
        self.assessment = self.make_assessment(passing_score=75)
        # siswa1: PG benar (2) + esai dinilai 6 -> 8/10 = 80 (tuntas). siswa2: esai belum dinilai.
        done = Attempt.objects.create(
            assessment=self.assessment, student=self.student, submitted_at=timezone.now(), score=8
        )
        Answer.objects.create(attempt=done, question=self.mc, choice=1, points=2)
        Answer.objects.create(attempt=done, question=self.essay, text="Bahasa markup", points=6)
        pending = Attempt.objects.create(
            assessment=self.assessment, student=self.student2, submitted_at=timezone.now(), is_late=True
        )
        Answer.objects.create(attempt=pending, question=self.mc, choice=0, points=0)
        Answer.objects.create(attempt=pending, question=self.essay, text="...", points=None)

    def download(self, user, **params):
        self.client.force_authenticate(user)
        url = reverse("assessment-results-export", args=[self.assessment.id])
        return self.client.get(url, params)

    def test_access(self):
        self.assertEqual(self.download(self.teacher).status_code, 200)
        self.assertEqual(self.download(self.admin).status_code, 200)
        self.assertEqual(self.download(self.student).status_code, 403)
        # Guru kelas lain tidak melihat asesmen ini sama sekali.
        self.assertEqual(self.download(self.other_teacher).status_code, 404)

    def test_unknown_file_type_rejected(self):
        self.assertEqual(self.download(self.teacher, file="pdf").status_code, 400)

    def test_xlsx_content(self):
        res = self.download(self.teacher)
        self.assertIn("spreadsheetml", res["Content-Type"])
        self.assertIn("Nilai Asesmen Kuis HTML - XI RPL 1.xlsx", res["Content-Disposition"])
        sheet = load_workbook(io.BytesIO(res.content))["Nilai"]
        rows = [list(r) for r in sheet.iter_rows(values_only=True)]
        header_index = next(i for i, r in enumerate(rows) if r[0] == "No")
        header = rows[header_index]
        self.assertEqual(header[-2:], ["Soal 1 (2)", "Soal 2 (8)"])
        table = {r[2]: dict(zip(header, r)) for r in rows[header_index + 1 :]}
        first = table["Siswa1"]
        self.assertEqual(first["Status"], "Tuntas")
        self.assertEqual(first["Nilai Akhir"], 80)
        self.assertEqual(first["KKM"], 75)
        self.assertEqual((first["Soal 1 (2)"], first["Soal 2 (8)"]), (2, 6))
        second = table["Siswa2"]
        self.assertEqual(second["Status"], "Menunggu penilaian esai")
        self.assertEqual(second["Terlambat"], "Ya")
        self.assertEqual(second["Esai Belum Dinilai"], 1)
        self.assertIsNone(second["Soal 2 (8)"])

    def test_csv_content(self):
        res = self.download(self.teacher, file="csv")
        self.assertIn("text/csv", res["Content-Type"])
        text = res.content.decode("utf-8")
        self.assertTrue(text.startswith("﻿"))
        lines = text.lstrip("﻿").splitlines()
        self.assertTrue(lines[0].startswith("No;NIS;Nama;Status"))
        siswa1 = next(line for line in lines if "Siswa1" in line).split(";")
        self.assertIn("Tuntas", siswa1)
        self.assertEqual(siswa1[-2:], ["2", "6"])

    def test_screen_results_unchanged(self):
        self.client.force_authenticate(self.teacher)
        res = self.client.get(reverse("assessment-results", args=[self.assessment.id]))
        self.assertEqual(res.status_code, 200)
        by_name = {row["student"]["full_name"]: row for row in res.data}
        self.assertEqual(by_name["Siswa1"]["result"]["status"], "passed")
        self.assertEqual(by_name["Siswa2"]["result"]["status"], "pending")
        self.assertEqual(by_name["Siswa2"]["attempt"]["ungraded"], 1)
