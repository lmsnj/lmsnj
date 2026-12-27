import io
from datetime import datetime

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from rest_framework.test import APITestCase

from apps.academics.models import TeachingAssignment
from apps.accounts.models import Role
from apps.assessments.models import Assessment, Attempt, Question

from .. import grades, services
from ..models import ClassMember, DescriptionBank, Predicate, ReportGrade, Student
from .helpers import RaporFixture, make_user

FORMATIVE_SAS = [
    {"label": "Formatif", "title_contains": "Kuis", "weight": 40},
    {"label": "SAS", "title_contains": "SAS", "weight": 60},
]


class PureTests(SimpleTestCase):
    def test_round_half_up_and_weights(self):
        self.assertEqual(grades.round_score(84.5), 85)
        self.assertEqual(grades.round_score(84.49), 84)
        self.assertEqual(grades.weighted_score([(40, 70), (60, 90)]), 82)
        self.assertEqual(grades.weighted_score([(40, None), (60, 90)]), 90)  # bobot dibagi ulang
        self.assertIsNone(grades.weighted_score([(100, None)]))

    def test_average_ignores_blank(self):
        self.assertEqual(grades.average([85, None, 80, 86]), 83.67)
        self.assertIsNone(grades.average([None]))


class GradeTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama", weights=FORMATIVE_SAS, order=1)
        self.mtk = self.make_curriculum("MTK", "Matematika", weights=[], order=2)  # manual
        self.assignment = TeachingAssignment.objects.create(
            teacher=self.guru, subject=self.pai.subject, classroom=self.classroom
        )
        self.ani_user = make_user("ani", Role.STUDENT, classroom=self.classroom, nis="1")
        self.budi_user = make_user("budi", Role.STUDENT, classroom=self.classroom, nis="2")
        self.ani = Student.objects.create(school=self.school, full_name="Ani", nis="1", user=self.ani_user)
        self.budi = Student.objects.create(school=self.school, full_name="Budi", nis="2", user=self.budi_user)
        self.citra = Student.objects.create(school=self.school, full_name="Citra", nis="3")  # tanpa akun
        for number, student in enumerate([self.ani, self.budi, self.citra], 1):
            ClassMember.objects.create(
                school=self.school, class_group=self.group, student=student, number=number
            )
        good = Predicate.objects.get(school=self.school, name="Baik")
        DescriptionBank.objects.create(
            school=self.school, program=self.program, semester_number=2, curriculum=self.pai, predicate=good,
            text="Cukup memahami ibadah.",
        )  # fmt: skip
        DescriptionBank.objects.create(
            school=self.school, program=self.program, semester_number=2, curriculum=self.pai,
            predicate=Predicate.objects.get(school=self.school, name="Sangat Baik"), text="Sangat memahami ibadah.",
        )  # fmt: skip
        quiz = self.assessment("Kuis Bab 1", 2026, 3)
        sas = self.assessment("SAS Genap", 2026, 6)
        self.assessment("SAS Ganjil", 2025, 12)  # semester lain: tidak dihitung
        self.attempt(quiz, self.ani_user, 7)  # 70
        self.attempt(sas, self.ani_user, 9)  # 90 -> 0.4*70 + 0.6*90 = 82
        self.attempt(sas, self.budi_user, 7.45)  # hanya SAS: 74.5 -> 75 (setengah ke atas)

    def assessment(self, title, year, month):
        due = timezone.make_aware(datetime(year, month, 10))
        a = Assessment.objects.create(
            teaching_assignment=self.assignment,
            title=title,
            due_at=due,
            passing_score=None,
            is_published=True,
        )
        Question.objects.create(assessment=a, text="Soal", choices=["A", "B"], correct_choice=0, points=10)
        return a

    def attempt(self, assessment, user, score):
        Attempt.objects.create(assessment=assessment, student=user, submitted_at=timezone.now(), score=score)

    def sheet(self):
        res = self.client.get(reverse("rpt-grades"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200, res.data)
        return res.data, {s["full_name"]: s for s in res.data["students"]}

    def test_pull_from_lms_with_weights(self):
        self.client.force_authenticate(self.guru)
        res = self.client.post(reverse("rpt-grades-pull"), {"class_group": self.group.pk}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["updated"], 2)
        self.assertEqual(res.data["without_account"], 1)
        data, rows = self.sheet()
        self.assertEqual([c["leger_code"] for c in data["curricula"]], ["PAI"])  # guru: hanya mapelnya
        cell = rows["Ani"]["cells"][str(self.pai.pk)]
        self.assertEqual((cell["score"], cell["source"], cell["predicate"]), (82, "lms", "Sangat Baik"))
        self.assertEqual(cell["description"], "Sangat memahami ibadah.")
        self.assertEqual(rows["Budi"]["cells"][str(self.pai.pk)]["score"], 75)
        self.assertIsNone(rows["Citra"]["cells"][str(self.pai.pk)]["score"])

    def test_override_kept_on_repull_and_reset(self):
        self.client.force_authenticate(self.guru)
        self.client.post(reverse("rpt-grades-pull"), {"class_group": self.group.pk}, format="json")
        url = reverse("rpt-grades")
        res = self.client.put(url, {"class_group": self.group.pk, "records": [
            {"student": self.ani.pk, "curriculum": self.pai.pk, "score": 70}]}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        res = self.client.post(reverse("rpt-grades-pull"), {"class_group": self.group.pk}, format="json")
        self.assertEqual(res.data["kept_overridden"], 1)
        grade = ReportGrade.objects.get(student=self.ani, curriculum=self.pai)
        self.assertEqual(
            (grade.score, grade.lms_score, grade.is_overridden, grade.source), (70, 82, True, "manual")
        )
        _, rows = self.sheet()
        self.assertEqual(rows["Ani"]["cells"][str(self.pai.pk)]["description"], "Cukup memahami ibadah.")
        self.client.put(url, {"class_group": self.group.pk, "records": [
            {"student": self.ani.pk, "curriculum": self.pai.pk, "reset": True}]}, format="json")  # fmt: skip
        grade.refresh_from_db()
        self.assertEqual((grade.score, grade.is_overridden), (82, False))

    def test_description_edit_and_predicate_change(self):
        self.client.force_authenticate(self.guru)
        self.client.post(reverse("rpt-grades-pull"), {"class_group": self.group.pk}, format="json")
        # rentang diubah: 82 kini "Baik" -> deskripsi otomatis ikut berubah
        Predicate.objects.filter(school=self.school, name="Sangat Baik").update(min_score=85)
        Predicate.objects.filter(school=self.school, name="Baik").update(max_score=84)
        _, rows = self.sheet()
        self.assertEqual(rows["Ani"]["cells"][str(self.pai.pk)]["description"], "Cukup memahami ibadah.")
        self.client.put(reverse("rpt-grades"), {"class_group": self.group.pk, "records": [
            {"student": self.ani.pk, "curriculum": self.pai.pk, "description": "Teks guru."}]}, format="json")  # fmt: skip
        _, rows = self.sheet()
        cell = rows["Ani"]["cells"][str(self.pai.pk)]
        self.assertEqual((cell["description"], cell["description_edited"]), ("Teks guru.", True))

    def test_manual_subject_average_and_validation(self):
        self.client.force_authenticate(self.admin)
        self.client.post(reverse("rpt-grades-pull"), {"class_group": self.group.pk}, format="json")
        url = reverse("rpt-grades")
        bad = self.client.put(url, {"class_group": self.group.pk, "records": [
            {"student": self.ani.pk, "curriculum": self.mtk.pk, "score": 101}]}, format="json")  # fmt: skip
        self.assertEqual(bad.status_code, 400)
        self.client.put(url, {"class_group": self.group.pk, "records": [
            {"student": self.ani.pk, "curriculum": self.mtk.pk, "score": 85}]}, format="json")  # fmt: skip
        data, rows = self.sheet()
        self.assertEqual(len(data["curricula"]), 2)
        self.assertEqual(rows["Ani"]["average"], 83.5)  # (82 + 85) / 2
        self.assertEqual(rows["Budi"]["average"], 75.0)
        self.assertFalse(ReportGrade.objects.get(student=self.ani, curriculum=self.mtk).is_overridden)

    def test_access(self):
        self.client.force_authenticate(self.other_teacher)
        res = self.client.get(reverse("rpt-grades"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 403)
        self.client.force_authenticate(self.wali)  # wali kelas: lihat semua mapel, tidak mengubah
        data, _ = self.sheet()
        self.assertEqual(len(data["curricula"]), 2)
        self.assertFalse(any(c["can_edit"] for c in data["curricula"]))
        self.assertEqual(data["state"], "draft")
        res = self.client.put(reverse("rpt-grades"), {"class_group": self.group.pk, "records": [
            {"student": self.ani.pk, "curriculum": self.mtk.pk, "score": 80}]}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 400)
        self.client.force_authenticate(self.guru)  # guru PAI tidak bisa mengubah Matematika
        res = self.client.put(reverse("rpt-grades"), {"class_group": self.group.pk, "records": [
            {"student": self.ani.pk, "curriculum": self.mtk.pk, "score": 80}]}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 400)
        res = self.client.get(reverse("rpt-grades-groups"))
        self.assertEqual([g["name"] for g in res.data["class_groups"]], ["X-RPL"])

    def test_import_excel_per_subject(self):
        self.client.force_authenticate(self.admin)
        res = self.client.get(
            reverse("rpt-grades-template"), {"class_group": self.group.pk, "curriculum": self.mtk.pk}
        )
        self.assertEqual(res.status_code, 200)
        sheet = load_workbook(io.BytesIO(res.content)).active
        self.assertEqual([c.value for c in sheet[2]][:5], ["No", "Nomor Induk", "NISN", "Nama", "Nilai"])
        workbook = Workbook()
        ws = workbook.active
        ws.append(["judul"])
        ws.append(["No", "Nomor Induk", "NISN", "Nama", "Nilai", "Deskripsi"])
        ws.append([1, "1", None, "Ani", 88, ""])
        ws.append([2, None, None, "budi", 77, "Catatan khusus"])
        buffer = io.BytesIO()
        workbook.save(buffer)
        data = {"class_group": self.group.pk, "curriculum": self.mtk.pk, "dry_run": "false",
                "file": SimpleUploadedFile("n.xlsx", buffer.getvalue())}  # fmt: skip
        res = self.client.post(reverse("rpt-grades-import"), data, format="multipart")
        self.assertEqual(res.status_code, 200, res.data)
        budi = ReportGrade.objects.get(student=self.budi, curriculum=self.mtk)
        self.assertEqual((budi.score, budi.source, budi.description), (77, "import", "Catatan khusus"))
