"""Pengumpulan Nilai (RPT-J05)."""

from datetime import date

from django.urls import reverse
from rest_framework.test import APITestCase

from apps.academics.models import TeachingAssignment
from apps.accounts.models import Role
from apps.chat.models import Message
from apps.monitoring.models import LeadershipAccess

from .. import services
from ..models import ClassMember, ReportGrade, Student, TeacherScore
from .helpers import RaporFixture, make_user


class CollectionTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.waka = make_user("waka", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=self.waka, position="waka_kurikulum")
        self.third = make_user("guru3", Role.TEACHER)
        # MTK diajar dua guru di LMS; guru struktur (guru3) tidak mengajar kelas ini
        self.mtk = self.make_curriculum("MTK", "Matematika", teacher=self.third)
        for teacher in (self.guru, self.other_teacher):
            TeachingAssignment.objects.create(
                teacher=teacher, subject=self.mtk.subject, classroom=self.classroom
            )
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama", order=1, teacher=self.wali)
        self.ani, self.budi = (self.member(name, i) for i, name in enumerate(["Ani", "Budi"], start=1))

    def member(self, name, number):
        student = Student.objects.create(school=self.school, full_name=name)
        ClassMember.objects.create(school=self.school, class_group=self.group, student=student, number=number)
        return student

    def grade(self, student, curriculum, source, *teachers):
        grade = ReportGrade.objects.create(
            school=self.school, student=student, curriculum=curriculum, term=self.term, class_group=self.group,
            score=80, source=source,
        )  # fmt: skip
        for teacher in teachers:
            TeacherScore.objects.create(school=self.school, grade=grade, teacher=teacher, score=80)

    def load(self, user=None):
        self.client.force_authenticate(user or self.waka)
        res = self.client.get(reverse("rpt-collection"))
        self.assertEqual(res.status_code, 200, res.data)
        return res.data

    def items(self, data):
        return {
            (row["name"], i["subject"]): (i["collected"], i["expected"], i["missing"])
            for row in data["teachers"]
            for i in row["items"]
        }

    def test_only_leaders_and_admin(self):
        for user in (self.guru, self.wali):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(reverse("rpt-collection")).status_code, 403)
        self.term.report_date = date(2026, 6, 20)
        self.term.save()
        self.assertEqual(self.load(self.admin)["report_date"], date(2026, 6, 20))

    def test_each_teacher_of_a_team_is_counted_separately(self):
        self.grade(self.ani, self.mtk, "form", self.guru)
        self.grade(self.budi, self.mtk, "lms")  # SAS hasil tarik LMS = belum dikumpulkan
        data = self.load()
        self.assertEqual(
            self.items(data),
            {
                ("Guru1", "Matematika"): (1, 2, ["Budi"]),
                ("Guru2", "Matematika"): (0, 2, ["Ani", "Budi"]),
                ("Wali1", "Pendidikan Agama"): (0, 2, ["Ani", "Budi"]),  # tanpa pengampu LMS -> guru struktur
            },
        )
        uploads = {row["name"]: row["last_upload"] for row in data["teachers"]}
        self.assertIsNotNone(uploads["Guru1"])
        self.assertIsNone(uploads["Guru2"])
        self.assertEqual((data["grades"], data["graded"]), (["X"], ["X"]))

    def test_typed_or_admin_score_counts_for_every_teacher(self):
        self.grade(self.ani, self.mtk, "manual")
        self.grade(self.budi, self.mtk, "form")  # diunggah admin: tanpa nilai per guru
        items = self.items(self.load())
        self.assertEqual(items[("Guru1", "Matematika")][0], 2)
        self.assertEqual(items[("Guru2", "Matematika")][0], 2)

    def test_upload_by_other_teacher_is_reported(self):
        self.grade(self.ani, self.mtk, "form", self.third)
        data = self.load()
        self.assertEqual(self.items(data)[("Guru1", "Matematika")][0], 0)
        self.assertEqual(
            [dict(r) for r in data["outside"]],
            [{"teacher": "Guru3", "subject": "Matematika", "class_group_name": "X-RPL", "count": 1}],
        )

    def test_remind_only_missing_and_chosen_grades(self):
        self.grade(self.ani, self.mtk, "form", self.guru)
        self.grade(self.budi, self.mtk, "form", self.guru)
        self.client.force_authenticate(self.waka)
        url, users = reverse("rpt-collection-remind"), [self.guru.id, self.other_teacher.id]
        res = self.client.post(url, {"users": users, "grades": ["XI"]}, format="json")
        self.assertEqual(res.data["sent"], 0)
        res = self.client.post(url, {"users": users, "grades": ["X"]}, format="json")
        self.assertEqual(res.data["sent"], 1)
        self.assertEqual([s["name"] for s in res.data["skipped"]], ["Guru1"])
        self.assertIn("Matematika X-RPL: belum dikumpulkan", Message.objects.get().body)
