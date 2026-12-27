"""Dasbor Progres Rapor (RPT-J01..J03)."""

from django.db.models import Q
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.academics.models import TeachingAssignment
from apps.accounts.models import Role
from apps.chat.models import Message
from apps.monitoring.models import LeadershipAccess

from .. import services
from ..models import ClassMember, ReportGrade, ReportStatus, SemesterRecord, Student
from .helpers import RaporFixture, make_user


class ProgressTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.waka = make_user("waka", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=self.waka, position="waka_kurikulum")
        self.mtk = self.make_curriculum("MTK", "Matematika", teacher=self.guru)
        # PAI tanpa guru di struktur kurikulum: penanggung jawab = guru pengampu di kelas LMS rombelnya.
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama", order=1)
        TeachingAssignment.objects.create(teacher=self.other_teacher, subject=self.pai.subject,
                                          classroom=self.classroom)  # fmt: skip
        self.ani = self.member("Ani", 1)
        self.budi = self.member("Budi", 2)
        for student, curriculum, score in (
            (self.ani, self.mtk, 80),
            (self.budi, self.mtk, 70),
            (self.ani, self.pai, 90),
        ):
            ReportGrade.objects.create(school=self.school, student=student, curriculum=curriculum, term=self.term,
                                       class_group=self.group, score=score)  # fmt: skip

    def member(self, name, number):
        student = Student.objects.create(school=self.school, full_name=name)
        ClassMember.objects.create(school=self.school, class_group=self.group, student=student, number=number)
        return student

    def message_to(self, user):
        return Message.objects.get(
            Q(conversation__user_a=user) | Q(conversation__user_b=user), sender=self.waka
        )

    def load(self, user):
        self.client.force_authenticate(user)
        return self.client.get(reverse("rpt-progress"))

    def test_only_leaders_and_admin(self):
        for user in (self.guru, self.wali):
            self.assertEqual(self.load(user).status_code, 403)
        for user in (self.waka, self.admin):
            self.assertEqual(self.load(user).status_code, 200)
        self.client.force_authenticate(self.wali)
        res = self.client.post(reverse("rpt-progress-remind"), {"users": [self.guru.id]}, format="json")
        self.assertEqual(res.status_code, 403)

    def test_counts_per_class_and_teacher(self):
        SemesterRecord.objects.create(school=self.school, student=self.ani, term=self.term, class_group=self.group, sick=1,
                                      homeroom_note="Rajin")  # fmt: skip
        ReportStatus.objects.create(
            school=self.school, class_group=self.group, term=self.term, state="submitted"
        )
        data = self.load(self.waka).json()
        totals = data["totals"]
        self.assertEqual(
            (totals["grades_filled"], totals["grades_expected"], totals["grades_percent"]), (3, 4, 75)
        )
        self.assertEqual(totals["states"]["submitted"], 1)
        row = data["class_groups"][0]
        self.assertEqual(row["state"], "submitted")
        self.assertEqual([s["subject"] for s in row["subjects_incomplete"]], ["Pendidikan Agama"])
        self.assertEqual((row["homeroom"]["attendance"], row["homeroom"]["note"]), (1, 1))
        teachers = {t["name"]: t for t in data["teachers"]}
        self.assertEqual((teachers["Guru1"]["percent"], teachers["Guru2"]["percent"]), (100, 50))
        self.assertEqual(data["teachers"][0]["name"], "Guru2")  # paling tertinggal di atas

    def test_subject_without_teacher_listed(self):
        TeachingAssignment.objects.all().delete()
        data = self.load(self.admin).json()
        self.assertEqual(data["teachers"][0]["name"], "Belum ada guru")
        self.assertIsNone(data["teachers"][0]["id"])

    def test_remind_sends_details_and_skips_complete(self):
        self.client.force_authenticate(self.waka)
        res = self.client.post(reverse("rpt-progress-remind"),
                               {"users": [self.guru.id, self.other_teacher.id, self.wali.id],
                                "message": "Halo {nama}:\n{rincian}"}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["sent"], 2)
        self.assertEqual(res.json()["skipped"], [{"name": "Guru1", "reason": "sudah lengkap"}])
        to_teacher = self.message_to(self.other_teacher)
        self.assertIn("Halo Guru2:", to_teacher.body)
        self.assertIn("Nilai Pendidikan Agama X-RPL: 1 siswa belum dinilai", to_teacher.body)
        to_wali = self.message_to(self.wali)
        self.assertIn("Data wali kelas X-RPL", to_wali.body)
        self.assertIn("catatan wali kelas 2 siswa", to_wali.body)

    def test_remind_validation(self):
        self.client.force_authenticate(self.admin)
        res = self.client.post(reverse("rpt-progress-remind"), {"users": []}, format="json")
        self.assertEqual(res.status_code, 400)
