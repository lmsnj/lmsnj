"""Syarat tambahan kartu ujian buatan admin (centang / angka), diisi pemeriksa yang ditunjuk."""

from datetime import date
from types import SimpleNamespace

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom
from apps.accounts.models import Role
from apps.common.testing import default_school

from . import services
from .models import ExamEvent, ExamRequirement, ExamRequirementResult
from .tests import YEAR, make_user


class RequirementCheckTests(APITestCase):
    """Fungsi murni requirement_check: tanpa isian = belum, tidak berlaku = lolos."""

    def requirement(self, **extra):
        values = dict(id=1, label="Syarat", kind="check", minimum=None, unit="", allow_not_applicable=False)
        values.update(extra)
        return SimpleNamespace(**values)

    def result(self, **extra):
        values = dict(checked=False, value=None, not_applicable=False)
        values.update(extra)
        return SimpleNamespace(**values)

    def test_check_kind(self):
        req = self.requirement()
        self.assertFalse(services.requirement_check(req)["passed"])
        self.assertTrue(services.requirement_check(req, self.result(checked=True))["passed"])

    def test_number_kind(self):
        req = self.requirement(kind="number", minimum=90, unit="%")
        self.assertFalse(services.requirement_check(req)["passed"])
        self.assertFalse(services.requirement_check(req, self.result(value=89.5))["passed"])
        check = services.requirement_check(req, self.result(value=90))
        self.assertTrue(check["passed"])
        self.assertEqual((check["value"], check["minimum"], check["unit"]), (90.0, 90.0, "%"))

    def test_not_applicable_only_when_allowed(self):
        na = self.result(not_applicable=True)
        self.assertFalse(services.requirement_check(self.requirement(), na)["passed"])
        self.assertTrue(services.requirement_check(self.requirement(allow_not_applicable=True), na)["passed"])


class RequirementTestBase(APITestCase):
    """Data & helper bersama (dipakai juga test_excel.py)."""

    def setUp(self):
        school = default_school()
        self.admin = make_user("admin1", Role.ADMIN)
        self.homeroom = make_user("wali", Role.TEACHER)
        self.officer = make_user("bendahara", Role.TEACHER)
        self.other = make_user("guru_lain", Role.TEACHER)
        self.rpl = Classroom.objects.create(
            school=school, name="XI RPL 1", grade="XI", major="RPL", academic_year=YEAR,
            homeroom_teacher=self.homeroom,
        )  # fmt: skip
        self.tkj = Classroom.objects.create(
            school=school, name="XI TKJ 1", grade="XI", major="TKJ", academic_year=YEAR
        )
        self.ani = make_user("ani", Role.STUDENT, classroom=self.rpl, nis="001")
        self.budi = make_user("budi", Role.STUDENT, classroom=self.rpl, nis="002")
        self.event = ExamEvent.objects.create(
            school=school, name="SAS Ganjil", academic_year=YEAR, grades=["XI"], exam_start=date(2026, 12, 16)
        )

    def create(self, **data):
        self.client.force_authenticate(self.admin)
        payload = {"event": self.event.id, "label": "Syarat", "kind": "check", "checker": "admin", **data}
        return self.client.post(reverse("exam-requirement-list"), payload, format="json")

    def make_requirements(self):
        self.kos = self.create(
            label="Lunas Kos Makan Wilayah Pusat", checker="users", checkers=[self.officer.id],
            allow_not_applicable=True,
        ).data  # fmt: skip
        self.quran = self.create(
            label="Kehadiran Pembinaan Al-Qur'an", kind="number", minimum=90, unit="%", checker="homeroom"
        ).data

    def eligibility(self, user, classroom=None):
        self.client.force_authenticate(user)
        url = reverse("exam-event-eligibility", args=[self.event.id])
        return self.client.get(url, {"classroom": (classroom or self.rpl).id})

    def save(self, user, records, classroom=None):
        self.client.force_authenticate(user)
        url = reverse("exam-event-eligibility", args=[self.event.id])
        data = {"classroom": (classroom or self.rpl).id, "records": records}
        return self.client.put(url, data, format="json")

    def row(self, response, student):
        return next(r for r in response.data["rows"] if r["student"] == student.id)


class ExamRequirementApiTests(RequirementTestBase):
    def test_admin_manages_requirements_with_validation(self):
        res = self.create(label="Kehadiran Al-Qur'an", kind="number", checker="admin")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("minimum", res.data)
        res = self.create(label="Lunas Kos", checker="users")
        self.assertIn("checkers", res.data)
        # Petugas harus guru sekolah ini.
        res = self.create(label="Lunas Kos", checker="users", checkers=[self.ani.id])
        self.assertIn("checkers", res.data)

        self.make_requirements()
        self.assertEqual([self.kos["order"], self.quran["order"]], [1, 2])
        self.assertEqual(self.kos["checker_names"], ["Bendahara"])
        event = self.client.get(reverse("exam-event-detail", args=[self.event.id])).data
        self.assertEqual([r["label"] for r in event["requirements"]][0], "Lunas Kos Makan Wilayah Pusat")

        res = self.client.post(
            reverse("exam-requirement-reorder"),
            {"event": self.event.id, "requirements": [self.quran["id"], self.kos["id"]]},
            format="json",
        )
        self.assertEqual([r["label"] for r in res.data][0], "Kehadiran Pembinaan Al-Qur'an")

        # Guru tidak boleh mengelola syarat.
        self.client.force_authenticate(self.officer)
        res = self.client.post(reverse("exam-requirement-list"), {"event": self.event.id}, format="json")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_unfilled_requirement_blocks_card_until_checked(self):
        self.make_requirements()
        row = self.row(self.eligibility(self.admin), self.ani)
        self.assertFalse(row["eligible"])
        self.assertEqual([c["passed"] for c in row["checks"]], [False, False])

        kos, quran = self.kos["id"], self.quran["id"]
        res = self.save(
            self.officer,
            [
                {"student": self.ani.id, "requirements": [{"requirement": kos, "checked": True}]},
                {"student": self.budi.id, "requirements": [{"requirement": kos, "not_applicable": True}]},
            ],
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        res = self.save(
            self.homeroom,
            [
                {"student": self.ani.id, "requirements": [{"requirement": quran, "value": "92.5"}]},
                {"student": self.budi.id, "requirements": [{"requirement": quran, "value": 80}]},
            ],
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertTrue(self.row(res, self.ani)["eligible"])
        budi = self.row(res, self.budi)
        self.assertFalse(budi["eligible"])
        self.assertEqual([c["passed"] for c in budi["checks"]], [True, False])

        cards = self.client.get(reverse("exam-event-cards", args=[self.event.id]), {"classroom": self.rpl.id})
        self.assertEqual([c["student"] for c in cards.data["cards"]], [self.ani.id])

        # Mengosongkan isian = kembali "belum diperiksa".
        self.save(
            self.homeroom, [{"student": self.ani.id, "requirements": [{"requirement": quran, "value": None}]}]
        )
        self.assertFalse(
            ExamRequirementResult.objects.filter(requirement_id=quran, student=self.ani).exists()
        )

    def test_checker_permissions(self):
        self.make_requirements()
        kos, quran = self.kos["id"], self.quran["id"]
        # Petugas membuka semua kelas acara; guru lain tidak membuka kelas mana pun.
        self.assertEqual(self.eligibility(self.officer, self.tkj).status_code, status.HTTP_200_OK)
        res = self.eligibility(self.officer)
        self.assertEqual(res.data["editable_requirements"], [kos])
        self.assertFalse(res.data["can_homeroom"])
        self.assertEqual(self.eligibility(self.other).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.eligibility(self.homeroom).data["editable_requirements"], [quran])

        # Petugas tidak boleh mengisi syarat milik wali kelas, persetujuan wali, atau pengecualian.
        entry = {"student": self.ani.id, "requirements": [{"requirement": quran, "value": 95}]}
        self.assertEqual(self.save(self.officer, [entry]).status_code, status.HTTP_403_FORBIDDEN)
        res = self.save(self.officer, [{"student": self.ani.id, "homeroom_checked": True}])
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        res = self.save(self.officer, [{"student": self.ani.id, "exempted": True, "exemption_reason": "x"}])
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        # Wali kelas lain (kelas TKJ tanpa wali) tidak bisa mengisi syarat wali kelas di kelas itu.
        self.assertEqual(self.eligibility(self.homeroom, self.tkj).status_code, status.HTTP_404_NOT_FOUND)

        # "Tidak berlaku" hanya untuk syarat yang mengizinkannya.
        entry = {"student": self.ani.id, "requirements": [{"requirement": quran, "not_applicable": True}]}
        self.assertEqual(self.save(self.admin, [entry]).status_code, status.HTTP_400_BAD_REQUEST)

    def test_kind_locked_after_results(self):
        self.make_requirements()
        self.save(
            self.admin,
            [{"student": self.ani.id, "requirements": [{"requirement": self.kos["id"], "checked": True}]}],
        )
        url = reverse("exam-requirement-detail", args=[self.kos["id"]])
        res = self.client.patch(url, {"kind": "number", "minimum": 1}, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.patch(url, {"label": "Lunas Kos Makan"}, format="json").status_code, 200)
        self.assertEqual(ExamRequirement.objects.get(pk=self.kos["id"]).label, "Lunas Kos Makan")
