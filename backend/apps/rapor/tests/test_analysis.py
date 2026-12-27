"""Analisis nilai, daftar remedial, dan nilai remedial dari LMS (Tahap 2e, RPT-H04..H06)."""

import io
from datetime import datetime

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from apps.academics.models import TeachingAssignment
from apps.accounts.models import Role
from apps.assessments.models import Assessment, Attempt, Question

from .. import analysis, grades, services
from ..models import AuditLog, ClassMember, GradeHistory, GradeSource, ReportGrade, SchoolProfile, Student
from .helpers import RaporFixture, make_user

SAS = [{"label": "SAS", "title_contains": "SAS", "weight": 100}]


class PureTests(SimpleTestCase):
    def test_remedial_score(self):
        self.assertEqual(grades.remedial_score(40, 75, None), 75)  # tanpa batas
        self.assertEqual(grades.remedial_score(40, 95, 70), 70)  # dibatasi
        self.assertEqual(grades.remedial_score(60, 95, 50), 60)  # tidak turun di bawah nilai awal
        self.assertEqual(grades.remedial_score(90, 90, 70), 90)  # tanpa remedial: batas tidak berlaku
        self.assertIsNone(grades.remedial_score(None, None, 70))

    def test_rank_ties(self):
        self.assertEqual(analysis.rank([("a", 85), ("b", 60), ("c", 60), ("d", 50)]),
                         {"a": 1, "b": 2, "c": 2, "d": 4})  # fmt: skip


class AnalysisTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama", weights=SAS, order=1)
        self.mtk = self.make_curriculum("MTK", "Matematika", order=2)
        self.assignment = TeachingAssignment.objects.create(
            teacher=self.guru, subject=self.pai.subject, classroom=self.classroom
        )
        self.ani_user = make_user("ani", Role.STUDENT, classroom=self.classroom, nis="1")
        self.budi_user = make_user("budi", Role.STUDENT, classroom=self.classroom, nis="2")
        self.ani = Student.objects.create(school=self.school, full_name="Ani", nis="1", user=self.ani_user)
        self.budi = Student.objects.create(school=self.school, full_name="Budi", nis="2", user=self.budi_user)
        self.citra = Student.objects.create(school=self.school, full_name="Citra", nis="3")
        for number, student in enumerate([self.ani, self.budi, self.citra], 1):
            ClassMember.objects.create(
                school=self.school, class_group=self.group, student=student, number=number
            )
        self.sas = Assessment.objects.create(
            teaching_assignment=self.assignment, title="SAS Genap", is_published=True, passing_score=75,
            remedial_attempts=1, due_at=timezone.make_aware(datetime(2026, 6, 10)),
        )  # fmt: skip
        Question.objects.create(
            assessment=self.sas, text="Soal", choices=["A", "B"], correct_choice=0, points=10
        )
        self.attempt(self.ani_user, 9)  # 90
        self.attempt(self.budi_user, 4)  # 40 -> perlu remedial

    def attempt(self, user, score, number=1):
        Attempt.objects.create(
            assessment=self.sas, student=user, submitted_at=timezone.now(), score=score, number=number
        )

    def pull(self, user=None):
        self.client.force_authenticate(user or self.guru)
        res = self.client.post(reverse("rpt-grades-pull"), {"class_group": self.group.pk}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        return res.data

    def score(self, student):
        return ReportGrade.objects.get(student=student, curriculum=self.pai).score

    def test_remedial_replaces_score_and_keeps_history(self):
        self.pull()
        self.assertEqual(self.score(self.budi), 40)
        self.attempt(self.budi_user, 9.5, number=2)  # remedial 95 -> lulus = KKM 75
        summary = self.pull()
        self.assertEqual(summary["remedial"], 1)
        self.assertEqual(self.score(self.budi), 75)
        history = GradeHistory.objects.get(grade__student=self.budi)
        self.assertEqual((history.old_score, history.new_score, history.reason), (40, 75, "remedial"))
        self.assertTrue(AuditLog.objects.filter(action="remedial", record_id=history.grade_id).exists())
        self.assertEqual(self.pull()["remedial"], 0)  # tarik ulang tidak menambah riwayat
        self.assertEqual(GradeHistory.objects.count(), 1)

    def test_remedial_cap_and_failed_remedial(self):
        SchoolProfile.objects.create(school=self.school, name="Sekolah", remedial_max_score=70)
        self.attempt(self.budi_user, 9.5, number=2)
        self.pull()  # tarik pertama setelah remedial: nilai lama = nilai sebelum remedial
        self.assertEqual(self.score(self.budi), 70)
        self.assertEqual(GradeHistory.objects.get().old_score, 40)
        self.assertEqual(self.score(self.ani), 90)  # tanpa remedial: tidak dibatasi
        Attempt.objects.filter(student=self.budi_user, number=2).update(score=5)  # remedial 50, belum lulus
        self.pull()
        self.assertEqual(self.score(self.budi), 50)

    def test_override_not_replaced(self):
        self.pull()
        ReportGrade.objects.filter(student=self.budi).update(
            score=45, is_overridden=True, source=GradeSource.MANUAL
        )
        self.attempt(self.budi_user, 9.5, number=2)
        summary = self.pull()
        self.assertEqual((summary["remedial"], self.score(self.budi)), (0, 45))

    def test_remedial_list(self):
        self.pull()
        self.client.force_authenticate(self.guru)
        res = self.client.get(reverse("rpt-remedial"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["lowest_predicate"]["name"], "Perlu Bimbingan")
        self.assertEqual([s["code"] for s in res.data["subjects"]], ["PAI"])  # guru: mapelnya saja
        rows = res.data["subjects"][0]["students"]
        self.assertEqual([r["full_name"] for r in rows], ["Budi"])
        self.assertTrue(rows[0]["needs_remedial"])
        self.assertEqual(rows[0]["lms_first"], 40)
        self.assertEqual(rows[0]["assessments"][0]["title"], "SAS Genap")
        self.attempt(self.budi_user, 9.5, number=2)
        self.pull()
        res = self.client.get(reverse("rpt-remedial"), {"class_group": self.group.pk})
        row = res.data["subjects"][0]["students"][0]
        self.assertFalse(row["needs_remedial"])
        self.assertEqual(row["history"][0]["new_score"], 75)

    def test_analysis_matches_leger_and_export(self):
        self.pull()
        for student, score in ((self.ani, 80), (self.budi, 80), (self.citra, 60)):
            ReportGrade.objects.create(school=self.school, student=student, curriculum=self.mtk, term=self.term,
                                       class_group=self.group, score=score, source=GradeSource.MANUAL)  # fmt: skip
        self.client.force_authenticate(self.wali)
        res = self.client.get(reverse("rpt-analysis"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200, res.data)
        pai = res.data["subjects"][0]
        self.assertEqual((pai["average"], pai["highest"], pai["lowest"], pai["count"], pai["missing"]),
                         (65.0, 90, 40, 2, 1))  # fmt: skip
        self.assertEqual(pai["top_students"], ["Ani"])
        self.assertEqual(pai["predicates"], {"Sangat Baik": 1, "Baik": 0, "Perlu Bimbingan": 1})
        ranking = [(r["full_name"], r["average"], r["rank"]) for r in res.data["ranking"]]
        self.assertEqual(ranking, [("Ani", 85.0, 1), ("Budi", 60.0, 2), ("Citra", 60.0, 2)])
        leger = self.client.get(reverse("rpt-leger"), {"class_group": self.group.pk}).data
        self.assertEqual([s["average"] for s in leger["students"]], [85.0, 60.0, 60.0])
        self.assertEqual(res.data["class_average"], 68.33)
        export = self.client.get(reverse("rpt-analysis-export"), {"class_group": self.group.pk})
        workbook = load_workbook(io.BytesIO(export.content))
        self.assertEqual(workbook.sheetnames, ["Analisis Mapel", "Peringkat"])
        self.assertEqual(workbook["Analisis Mapel"]["E3"].value, 65)

    def test_access(self):
        self.client.force_authenticate(self.guru)  # bukan wali kelas: tidak boleh analisis rombel
        self.assertEqual(
            self.client.get(reverse("rpt-analysis"), {"class_group": self.group.pk}).status_code, 403
        )
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(
            self.client.get(reverse("rpt-remedial"), {"class_group": self.group.pk}).status_code, 403
        )
        self.client.force_authenticate(self.admin)
        res = self.client.patch(
            reverse("rpt-profile"), {"name": "Sekolah", "remedial_max_score": 75}, format="json"
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(grades.remedial_cap(self.school), 75)
