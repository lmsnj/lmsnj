"""PKL (Tahap 3 langkah 3a, RPT-E01..E03): TP, penempatan & nilai, akses pembimbing, salin ke mapel, Excel, cetak."""

import io
import os
from datetime import date
from pathlib import Path
from unittest import skipUnless

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from .. import services
from ..models import (
    ClassMember,
    GradeHistory,
    GradeSource,
    PklGrade,
    PklObjective,
    PklPlacement,
    Predicate,
    ReportGrade,
    ReportState,
    ReportStatus,
    Student,
)
from .helpers import RaporFixture

SAMPLE_DIR = os.environ.get("RAPOR_SAMPLE_DIR", "")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class PklTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.predicates = {p.name: p for p in Predicate.objects.filter(school=self.school)}
        self.ani = Student.objects.create(school=self.school, full_name="Ani", nisn="0000000001")
        self.budi = Student.objects.create(school=self.school, full_name="Budi")
        for number, student in enumerate([self.ani, self.budi], 1):
            ClassMember.objects.create(
                school=self.school, class_group=self.group, student=student, number=number
            )
        self.client.force_authenticate(self.admin)
        self.tp1 = self.add_objective(
            "Menerapkan etika kerja", {"Sangat Baik": "Etika sangat baik", "Baik": "Etika baik"}
        )
        self.tp2 = self.add_objective("Menerapkan kompetensi teknis", {"Sangat Baik": "Teknis sangat baik"})

    def add_objective(self, statement, texts):
        res = self.client.post(
            reverse("rpt-pkl-objectives"),
            {"program": self.program.pk, "statement": statement,
             "descriptions": {str(self.predicates[k].id): v for k, v in texts.items()}},
            format="json",
        )  # fmt: skip
        self.assertEqual(res.status_code, 201, res.data)
        return PklObjective.objects.get(pk=res.data["id"])

    def put(self, records, user=None):
        self.client.force_authenticate(user or self.admin)
        return self.client.put(
            reverse("rpt-pkl"), {"class_group": self.group.pk, "records": records}, format="json"
        )

    def sheet(self, user=None):
        self.client.force_authenticate(user or self.admin)
        res = self.client.get(reverse("rpt-pkl"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200, res.data)
        return res.data, {s["full_name"]: s for s in res.data["students"]}

    def fill(self):
        res = self.put([
            {"student": self.ani.pk, "place": "PT Maju", "starts_on": "2026-01-05", "ends_on": "2026-03-31",
             "instructor": "Pak Dudi", "mentor": self.guru.pk, "sick": 1, "note": "Rajin.",
             "scores": {str(self.tp1.pk): 90, str(self.tp2.pk): 85},
             "descriptions": {str(self.tp2.pk): "Teks khusus pembimbing."}},
            {"student": self.budi.pk, "place": "CV Jaya", "mentor_name": "Bu Rina",
             "scores": {str(self.tp1.pk): 70, str(self.tp2.pk): 80}},
        ])  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)

    def test_objectives_settings(self):
        res = self.client.get(reverse("rpt-pkl-objectives"), {"program": self.program.pk})
        self.assertEqual([o["statement"] for o in res.data["objectives"]],
                         ["Menerapkan etika kerja", "Menerapkan kompetensi teknis"])  # fmt: skip
        self.assertEqual(res.data["objectives"][0]["order"], 1)
        self.client.force_authenticate(self.guru)
        res = self.client.post(reverse("rpt-pkl-objectives"), {"program": self.program.pk, "statement": "x"},
                               format="json")  # fmt: skip
        self.assertEqual(res.status_code, 403)
        self.client.force_authenticate(self.admin)
        self.fill()
        url = reverse("rpt-pkl-objectives") + f"?id={self.tp1.pk}"
        self.assertEqual(self.client.delete(url).status_code, 400)  # sudah bernilai

    def test_save_and_sheet(self):
        self.fill()
        data, rows = self.sheet()
        ani = rows["Ani"]
        self.assertEqual(
            (ani["place"], str(ani["starts_on"]), ani["mentor_name"]), ("PT Maju", "2026-01-05", "Guru1")
        )
        self.assertEqual(ani["average"], 87.5)
        self.assertEqual(ani["cells"][str(self.tp1.pk)]["description"], "Etika sangat baik")  # otomatis
        self.assertTrue(ani["cells"][str(self.tp2.pk)]["description_edited"])
        self.assertEqual(rows["Budi"]["mentor_name"], "Bu Rina")
        self.assertEqual(rows["Budi"]["cells"][str(self.tp1.pk)]["description"], "Etika baik")
        self.assertTrue(data["full_edit"])

    def test_mentor_sees_and_grades_only_mentees(self):
        self.fill()
        data, rows = self.sheet(self.guru)
        self.assertTrue(data["mentor_only"])
        self.assertEqual(list(rows), ["Ani"])
        res = self.put(
            [{"student": self.ani.pk, "place": "Ganti", "scores": {str(self.tp1.pk): 95}}], self.guru
        )
        self.assertEqual(res.status_code, 200, res.data)
        placement = PklPlacement.objects.get(student=self.ani)
        self.assertEqual(placement.place, "PT Maju")  # penempatan tidak diubah pembimbing
        self.assertEqual(PklGrade.objects.get(placement=placement, objective=self.tp1).score, 95)
        res = self.put([{"student": self.budi.pk, "scores": {str(self.tp1.pk): 95}}], self.guru)
        self.assertEqual(res.status_code, 400)
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(self.client.get(reverse("rpt-pkl"), {"class_group": self.group.pk}).status_code, 403)
        self.client.force_authenticate(self.guru)
        self.assertEqual(
            self.client.get(reverse("rpt-pkl-export"), {"class_group": self.group.pk}).status_code, 403
        )

    def test_validation_and_lock(self):
        res = self.put([{"student": self.ani.pk, "starts_on": "2026-03-01", "ends_on": "2026-02-01"}])
        self.assertEqual(res.status_code, 400)
        res = self.put([{"student": self.ani.pk, "scores": {str(self.tp1.pk): 101}}])
        self.assertEqual(res.status_code, 400)
        self.assertFalse(PklPlacement.objects.exists())  # semua atau tidak sama sekali
        ReportStatus.objects.create(
            school=self.school, class_group=self.group, term=self.term, state=ReportState.FINAL
        )
        self.assertEqual(self.put([{"student": self.ani.pk, "place": "X"}]).status_code, 400)

    def test_copy_average_to_subject(self):
        self.fill()
        curriculum = self.make_curriculum("PKL", "Praktik Kerja Lapangan")
        ReportGrade.objects.create(school=self.school, student=self.budi, curriculum=curriculum, term=self.term,
                                   class_group=self.group, score=60, source=GradeSource.MANUAL)  # fmt: skip
        res = self.client.post(reverse("rpt-pkl-copy"), {"class_group": self.group.pk, "curriculum": curriculum.pk},
                               format="json")  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["copied"], res.data["kept"]), (1, 1))
        grade = ReportGrade.objects.get(student=self.ani, curriculum=curriculum)
        self.assertEqual((grade.score, grade.source), (88, GradeSource.PKL))  # 87,5 -> 88
        self.assertEqual(ReportGrade.objects.get(student=self.budi, curriculum=curriculum).score, 60)

    def test_copy_after_submission_logged(self):
        # RPT-G05: rombel pernah diajukan -> salin rata-rata PKL tercatat di riwayat nilai
        self.fill()
        curriculum = self.make_curriculum("PKL", "Praktik Kerja Lapangan")
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                    submitted_at=timezone.now())  # fmt: skip
        self.client.post(reverse("rpt-pkl-copy"), {"class_group": self.group.pk, "curriculum": curriculum.pk},
                         format="json")  # fmt: skip
        history = GradeHistory.objects.get(grade__student=self.ani)
        self.assertEqual((history.old_score, history.new_score, history.reason), (None, 88, "pkl"))

    def upload(self, content, name="LEGER_PKL.xlsx"):
        return SimpleUploadedFile(name, content, content_type=XLSX)

    def import_file(self, content, dry_run):
        return self.client.post(
            reverse("rpt-pkl-import"),
            {
                "class_group": self.group.pk,
                "file": self.upload(content),
                "dry_run": "true" if dry_run else "false",
            },
            format="multipart",
        )

    def test_export_import_round_trip(self):
        self.fill()
        before = self.sheet()[1]
        exported = self.client.get(reverse("rpt-pkl-export"), {"class_group": self.group.pk}).content
        workbook = load_workbook(io.BytesIO(exported))
        self.assertEqual(workbook.sheetnames, ["LEGER PKL", "CAPAIAN PKL"])
        self.assertEqual(workbook["LEGER PKL"]["H9"].value, "TP1")
        PklPlacement.objects.all().delete()
        res = self.import_file(exported, dry_run=True)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["errors"], [])
        self.assertFalse(PklPlacement.objects.exists())
        res = self.import_file(exported, dry_run=False)
        self.assertTrue(res.data["saved"], res.data)
        after = self.sheet()[1]
        for name in ("Ani", "Budi"):
            for field in (
                "place",
                "starts_on",
                "ends_on",
                "instructor",
                "mentor_name",
                "average",
                "note",
                "cells",
            ):
                self.assertEqual(after[name][field], before[name][field], (name, field))
        self.assertEqual(PklPlacement.objects.get(student=self.ani).mentor, self.guru)  # nama guru dikenali

    def test_import_creates_objectives_and_rejects_template(self):
        self.fill()
        exported = self.client.get(reverse("rpt-pkl-export"), {"class_group": self.group.pk}).content
        PklPlacement.objects.all().delete()
        PklObjective.objects.all().delete()
        res = self.import_file(exported, dry_run=False)
        self.assertTrue(res.data["saved"], res.data)
        self.assertEqual(res.data["objectives_created"], 2)
        self.assertEqual(PklObjective.objects.get(order=1).descriptions.count(), 2)
        workbook = load_workbook(io.BytesIO(exported))
        sheet = workbook["LEGER PKL"]
        for col in range(3, sheet.max_column + 1):  # kosongkan baris Budi: tinggal satu baris contoh
            sheet.cell(12, col).value = None
        buffer = io.BytesIO()
        workbook.save(buffer)
        res = self.import_file(buffer.getvalue(), dry_run=True)
        self.assertEqual(res.status_code, 400)
        self.assertIn("template", str(res.data))

    def test_print_and_template(self):
        self.fill()
        self.term.report_date = date(2026, 6, 20)
        self.term.save()
        res = self.client.get(
            reverse("rpt-pkl-print"), {"class_group": self.group.pk, "student": self.ani.pk}
        )
        self.assertEqual(res.status_code, 200, res.data)
        student = res.data["students"][0]
        self.assertEqual(student["starts_on"], "5 Januari 2026")
        self.assertEqual(student["mentor"]["name"], "Guru1")
        self.assertEqual([o["score"] for o in student["objectives"]], [90, 85])
        self.assertEqual(res.data["template"]["options"]["mentor_label"], "Guru Pembimbing,")
        res = self.client.get(reverse("rpt-print-template"), {"document_type": "rapor_pkl"})
        keys = [k for k, *_ in res.data["text_options"]]
        self.assertIn("mentor_label", keys)
        self.assertNotIn("homeroom_label", keys)
        self.client.force_authenticate(self.guru)  # pembimbing: hanya siswanya
        res = self.client.get(
            reverse("rpt-pkl-print"), {"class_group": self.group.pk, "student": self.budi.pk}
        )
        self.assertEqual(res.status_code, 403)


@skipUnless(
    SAMPLE_DIR and Path(SAMPLE_DIR).is_dir(), "Set RAPOR_SAMPLE_DIR ke folder file contoh (tidak di-commit)."
)
class RealPklTests(RaporFixture, APITestCase):
    def test_real_file_template_rejected(self):
        """LEGER PKL di file contoh masih template (satu baris contoh) -> ditolak dengan pesan."""
        self.make_base()
        self.client.force_authenticate(self.admin)
        path = next(Path(SAMPLE_DIR).glob("*RAPOR*.xlsx"))
        with open(path, "rb") as handle:
            upload = SimpleUploadedFile(path.name, handle.read(), content_type=XLSX)
        res = self.client.post(reverse("rpt-pkl-import"), {"class_group": self.group.pk, "file": upload},
                               format="multipart")  # fmt: skip
        self.assertEqual(res.status_code, 400)
        self.assertIn("template", str(res.data))
