"""Rilis rapor ke akun siswa (Tahap 4 langkah 4c: RPT-G04)."""

from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import Role
from apps.monitoring.models import LeadershipAccess

from .. import services
from ..models import AuditLog, ClassMember, DocumentIssue, ReportGrade, ReportState, ReportStatus, Student
from .helpers import RaporFixture, make_user


class ReleaseTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.waka = make_user("waka", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=self.waka, position="waka_kurikulum")
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama")
        self.ani_user = make_user("ani", Role.STUDENT)
        self.budi_user = make_user("budi", Role.STUDENT)
        self.ani = self.member("Ani", 1, self.ani_user)
        self.budi = self.member("Budi", 2, self.budi_user)
        self.status = ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                                  state=ReportState.FINAL)  # fmt: skip

    def member(self, name, number, user):
        student = Student.objects.create(school=self.school, full_name=name, user=user)
        ClassMember.objects.create(school=self.school, class_group=self.group, student=student, number=number)
        ReportGrade.objects.create(school=self.school, student=student, curriculum=self.pai, term=self.term,
                                   class_group=self.group, score=80 + number)  # fmt: skip
        return student

    def act(self, user, action, **data):
        self.client.force_authenticate(user)
        return self.client.post(reverse("rpt-report-status"),
                                {"class_group": self.group.pk, "action": action, **data}, format="json")  # fmt: skip

    def my_reports(self, user):
        self.client.force_authenticate(user)
        return self.client.get(reverse("rpt-my-reports"))

    def my_print(self, user):
        self.client.force_authenticate(user)
        return self.client.get(
            reverse("rpt-my-report-print"), {"class_group": self.group.pk, "term": self.term.pk}
        )

    def test_release_permissions_and_requires_final(self):
        self.assertEqual(self.act(self.wali, "release").status_code, 403)
        res = self.act(self.waka, "release")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["released_at"])
        self.assertEqual((res.data["can"]["release"], res.data["can"]["withdraw"]), (False, True))
        self.assertEqual(self.act(self.waka, "release").status_code, 400)  # sudah dirilis
        self.assertTrue(AuditLog.objects.filter(action="release").exists())
        self.status.state, self.status.released_at = ReportState.DRAFT, None
        self.status.save()
        self.assertEqual(self.act(self.admin, "release").status_code, 400)  # belum Final

    def test_student_sees_only_released_own_report(self):
        self.assertEqual(self.my_reports(self.ani_user).data["reports"], [])
        self.assertEqual(self.my_print(self.ani_user).status_code, 404)
        self.act(self.waka, "release")
        reports = self.my_reports(self.ani_user).data["reports"]
        self.assertEqual([(r["class_group_name"], r["semester_number"]) for r in reports], [("X-RPL", 2)])
        params = {"class_group": self.group.pk, "term": self.term.pk, "pratinjau": 1}
        preview = self.client.get(reverse("rpt-my-report-print"), params).data
        self.assertEqual([s["full_name"] for s in preview["students"]], ["Ani"])
        self.assertNotIn("roster", preview)  # nama teman sekelas tidak dikirim
        self.assertFalse(DocumentIssue.objects.exists())
        res = self.my_print(self.ani_user)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([s["full_name"] for s in res.data["students"]], ["Ani"])  # hanya dirinya
        self.assertTrue(res.data["students"][0]["verification"]["code"])
        # kode sama dengan cetakan sekolah
        self.client.force_authenticate(self.admin)
        school_print = self.client.get(reverse("rpt-report-print"), {"class_group": self.group.pk})
        self.assertEqual(
            school_print.data["students"][0]["verification"], res.data["students"][0]["verification"]
        )
        self.assertEqual(DocumentIssue.objects.filter(student=self.ani).count(), 1)

    def test_unlock_withdraws_release(self):
        self.act(self.waka, "release")
        res = self.act(self.admin, "unlock", note="Perbaiki nilai")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIsNone(res.data["released_at"])
        self.assertEqual(self.my_reports(self.ani_user).data["reports"], [])
        self.status.refresh_from_db()
        self.status.state = ReportState.FINAL
        self.status.save()
        self.assertEqual(
            self.my_reports(self.ani_user).data["reports"], []
        )  # Final lagi tetap harus dirilis ulang

    def test_withdraw(self):
        self.act(self.waka, "release")
        self.assertEqual(self.act(self.waka, "withdraw").status_code, 200)
        self.assertEqual(self.my_print(self.ani_user).status_code, 404)

    def test_access_rules(self):
        self.act(self.waka, "release")
        self.client.force_authenticate(self.guru)
        self.assertEqual(self.client.get(reverse("rpt-my-reports")).status_code, 403)
        outsider = make_user("cici", Role.STUDENT)  # akun belum dihubungkan ke buku induk
        self.assertEqual(self.my_reports(outsider).data, {"linked": False, "reports": []})
        self.assertEqual(self.my_print(outsider).status_code, 404)
