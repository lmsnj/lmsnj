"""Progres Wali Kelas (RPT-J06)."""

from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import Role
from apps.chat.models import Message
from apps.monitoring.models import LeadershipAccess

from .. import services
from ..models import ClassGroup, ClassMember, ReportGrade, ReportState, ReportStatus, SemesterRecord, Student
from .helpers import YEAR, RaporFixture, make_user


class HomeroomProgressTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.waka = make_user("waka", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=self.waka, position="waka_kurikulum")
        self.other_wali = make_user("wali2", Role.TEACHER)
        self.other_group = ClassGroup.objects.create(
            school=self.school, academic_year=YEAR, name="X-TKJ", grade="X", phase="E", program=self.program,
            homeroom_teacher=self.other_wali,
        )  # fmt: skip
        self.mtk = self.make_curriculum("MTK", "Matematika", teacher=self.guru)
        self.ani = self.member("Ani", 1, nisn="1", nis="1")
        self.budi = self.member("Budi", 2)
        self.member("Cici", 1, group=self.other_group)

    def member(self, name, number, group=None, **extra):
        student = Student.objects.create(school=self.school, full_name=name, **extra)
        ClassMember.objects.create(
            school=self.school, class_group=group or self.group, student=student, number=number
        )
        return student

    def record(self, student, **values):
        SemesterRecord.objects.create(
            school=self.school, student=student, term=self.term, class_group=self.group, **values
        )

    def load(self, user):
        self.client.force_authenticate(user)
        res = self.client.get(reverse("rpt-homeroom-progress"))
        self.assertEqual(res.status_code, 200, res.data)
        return res.data

    def remind(self, *users):
        self.client.force_authenticate(self.waka)
        return self.client.post(
            reverse("rpt-homeroom-progress-remind"), {"users": [u.id for u in users]}, format="json"
        )

    def test_leaders_see_all_homeroom_only_own_and_others_refused(self):
        self.assertEqual([g["name"] for g in self.load(self.waka)["class_groups"]], ["X-RPL", "X-TKJ"])
        self.assertFalse(self.load(self.admin)["own"])
        own = self.load(self.wali)
        self.assertTrue(own["own"])
        self.assertEqual([g["name"] for g in own["class_groups"]], ["X-RPL"])
        self.client.force_authenticate(self.guru)
        self.assertEqual(self.client.get(reverse("rpt-homeroom-progress")).status_code, 403)
        for user in (self.guru, self.wali):  # wali kelas melihat, tetapi tidak bisa mengirim pengingat
            self.client.force_authenticate(user)
            res = self.client.post(
                reverse("rpt-homeroom-progress-remind"), {"users": [self.wali.id]}, format="json"
            )
            self.assertEqual(res.status_code, 403)
        self.client.force_authenticate(self.wali)
        self.assertTrue(self.client.get(reverse("rpt-access")).data["homeroom"])

    def test_missing_parts_and_what_waits_for_others(self):
        self.record(self.ani, sick=0, homeroom_note="Bagus")  # 0 hari = sudah diisi
        self.record(self.budi, homeroom_note="Tingkatkan")
        ReportGrade.objects.create(
            school=self.school, student=self.ani, curriculum=self.mtk, term=self.term, class_group=self.group,
            score=80, source="manual",
        )  # fmt: skip
        row = self.load(self.wali)["class_groups"][0]
        self.assertEqual(row["missing"], {"attendance": ["Budi"], "note": []})
        self.assertEqual(row["without_extras"], ["Ani", "Budi"])
        self.assertEqual((row["waiting"]["grades"], row["waiting"]["identity"]), (1, ["Budi"]))
        self.assertIsNotNone(row["last_update"])

    def test_remind_lists_own_gaps_and_skips_submitted(self):
        self.record(self.ani, sick=1)
        ReportStatus.objects.create(
            school=self.school, class_group=self.other_group, term=self.term, state=ReportState.SUBMITTED
        )
        res = self.remind(self.wali, self.other_wali)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["sent"], [s["name"] for s in res.data["skipped"]]), (1, ["Wali2"]))
        self.assertIn(
            "- X-RPL: ketidakhadiran 1 siswa, catatan wali kelas 2 siswa belum diisi",
            Message.objects.get().body,
        )
