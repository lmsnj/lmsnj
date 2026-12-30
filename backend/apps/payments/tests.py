import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import SimpleTestCase, TransactionTestCase
from django.urls import reverse
from openpyxl import Workbook, load_workbook
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom
from apps.accounts.models import Role, User
from apps.common.testing import default_school
from apps.school_settings.models import SchoolSetting
from apps.schools.models import Level, School

from . import services
from .models import PaymentStatus
from .periods import MONTHS, PERIODS, parse_period, period_label, period_options

YEAR = "2026/2027"
HEADER = ["NIS*", "Nama Siswa", "Tahun Ajaran", "Lunas Sampai Triwulan*", "Keterangan"]


def make_user(username, role, school=None, **extra):
    user = User.objects.create_user(
        username=username, password="x", full_name=username.title(), role=role, **extra
    )
    user.schools.add(school or default_school())
    return user


def excel(rows, header=HEADER):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Pembayaran"
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return SimpleUploadedFile("bayar.xlsx", buffer.getvalue())


class PaymentTests(APITestCase):
    def setUp(self):
        self.admin = make_user("admin1", Role.ADMIN)
        self.teacher = make_user("guru1", Role.TEACHER)
        self.rpl = Classroom.objects.create(
            school=default_school(), name="XI RPL 1", grade="XI", major="RPL", academic_year=YEAR
        )
        self.ani = make_user("ani", Role.STUDENT, classroom=self.rpl, nis="001")
        self.budi = make_user("budi", Role.STUDENT, classroom=self.rpl, nis="002")
        other = School.objects.create(code="mtsnj", name="MTs", level=Level.MTS)
        self.outsider = make_user("luar", Role.STUDENT, school=other, nis="003")
        self.url = reverse("payments")

    def test_list_defaults_to_zero_and_bulk_save(self):
        self.client.force_authenticate(self.admin)
        res = self.client.get(self.url, {"classroom": self.rpl.id})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["academic_year"], YEAR)
        self.assertEqual([r["paid_months"] for r in res.data["rows"]], [0, 0])

        records = [
            {"student": self.ani.id, "paid_months": 6},
            {"student": self.budi.id, "paid_months": 12, "note": "Lunas"},
        ]
        res = self.client.put(self.url, {"academic_year": YEAR, "records": records}, format="json")
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        res = self.client.put(
            self.url,
            {"academic_year": YEAR, "records": [{"student": self.ani.id, "paid_months": 9}]},
            format="json",
        )
        self.assertEqual(services.paid_months([self.ani.id, self.budi.id, self.outsider.id], YEAR),
                         {self.ani.id: 9, self.budi.id: 12, self.outsider.id: 0})  # fmt: skip
        self.assertEqual(PaymentStatus.objects.count(), 2)

    def test_validation_and_access(self):
        self.client.force_authenticate(self.admin)
        bad = [{"student": self.ani.id, "paid_months": 13}]
        self.assertEqual(
            self.client.put(self.url, {"academic_year": YEAR, "records": bad}, format="json").status_code, 400
        )
        outsider = [{"student": self.outsider.id, "paid_months": 1}]
        res = self.client.put(self.url, {"academic_year": YEAR, "records": outsider}, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_400_BAD_REQUEST)

        for user in (self.teacher, self.ani):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(self.url, {"classroom": self.rpl.id}).status_code, 403)

    def test_import_excel(self):
        self.client.force_authenticate(self.admin)
        template = self.client.get(reverse("payments-template"))
        self.assertEqual(
            load_workbook(io.BytesIO(template.content)).sheetnames[:2], ["Petunjuk", "Pembayaran"]
        )

        url = reverse("payments-import")
        rows = [["001", "Ani", "", "2", ""], ["003", "Luar", "", "1", ""], ["002", "", "2026/2027", "9", ""]]
        res = self.client.post(url, {"file": excel(rows), "dry_run": "true"}, format="multipart")
        self.assertEqual(res.data["summary"], {"total": 3, "valid": 1, "invalid": 2})
        res = self.client.post(url, {"file": excel(rows), "dry_run": "false"}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(PaymentStatus.objects.exists())

        good = [["001", "Ani", "", "2", ""], ["002", "Budi", YEAR, "4", "Lunas"]]
        res = self.client.post(url, {"file": excel(good), "dry_run": "false"}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(
            dict(PaymentStatus.objects.values_list("student__nis", "paid_months")), {"001": 6, "002": 12}
        )

    def test_import_follows_billing_period(self):
        """Sekolah bulanan: kolom & pilihan memakai nama bulan; file triwulan ditolak, bukan salah baca."""
        SchoolSetting.objects.create(school=default_school(), key="pembayaran.periode", value="bulanan")
        self.client.force_authenticate(self.admin)
        template = load_workbook(io.BytesIO(self.client.get(reverse("payments-template")).content))
        header = [cell.value for cell in template["Pembayaran"][1]]
        self.assertEqual(header[3].rstrip("* "), "Lunas Sampai Bulan")

        url = reverse("payments-import")
        rows = [["001", "", "", "januari", ""], ["002", "", "", 3, ""]]
        old = self.client.post(url, {"file": excel(rows), "dry_run": "true"}, format="multipart")
        self.assertEqual(old.status_code, status.HTTP_400_BAD_REQUEST)
        file = excel(rows, header)
        res = self.client.post(url, {"file": file, "dry_run": "false"}, format="multipart")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(
            dict(PaymentStatus.objects.values_list("student__nis", "paid_months")), {"001": 7, "002": 3}
        )


class PeriodTests(SimpleTestCase):
    def test_every_period_ends_at_full_year_and_roundtrips(self):
        for period, (_, step) in PERIODS.items():
            options = period_options(period)
            self.assertEqual(options[0], (0, "Belum bayar"))
            self.assertEqual(options[-1][0], MONTHS)
            self.assertEqual(len(options), MONTHS // step + 1)
            for number, (months, label) in enumerate(options):
                self.assertEqual(parse_period(label, period), months)
                self.assertEqual(parse_period(number, period), months)

    def test_labels(self):
        self.assertEqual(period_label(6, "bulanan"), "Desember")
        self.assertEqual(period_label(6, "triwulan"), "Triwulan 2")
        self.assertEqual(period_label(6, "semester"), "Semester 1")
        self.assertEqual(period_label(7, "triwulan"), "Januari")  # tidak pas dengan periode
        self.assertEqual(period_label(12, "tahunan"), "Setahun")
        self.assertIsNone(parse_period("9", "triwulan"))


class MonthsMigrationTests(TransactionTestCase):
    def test_quarters_become_months_and_back(self):
        before = [("payments", "0001_initial"), ("exams", "0004_exam_committee")]
        after = [("payments", "0002_paid_months"), ("exams", "0005_min_paid_months")]
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        try:
            executor.migrate(before)
            apps = executor.loader.project_state(before).apps
            student = User.objects.create_user(username="lama", password="x", full_name="Lama")
            apps.get_model("payments", "PaymentStatus").objects.create(
                student_id=student.id, academic_year=YEAR, paid_quarter=2
            )
            event = {"school_id": default_school().id, "academic_year": YEAR, "exam_start": "2026-12-01"}
            events = apps.get_model("exams", "ExamEvent").objects
            events.create(name="Ada", min_paid_quarter=3, **event)
            events.create(name="Tanpa", min_paid_quarter=None, **event)

            executor = MigrationExecutor(connection)
            executor.migrate(after)
            apps = executor.loader.project_state(after).apps
            self.assertEqual(apps.get_model("payments", "PaymentStatus").objects.get().paid_months, 6)
            events = apps.get_model("exams", "ExamEvent").objects
            self.assertEqual(dict(events.values_list("name", "min_paid_months")), {"Ada": 9, "Tanpa": None})

            executor = MigrationExecutor(connection)
            executor.migrate(before)
            apps = executor.loader.project_state(before).apps
            self.assertEqual(apps.get_model("payments", "PaymentStatus").objects.get().paid_quarter, 2)
        finally:
            MigrationExecutor(connection).migrate(latest)
