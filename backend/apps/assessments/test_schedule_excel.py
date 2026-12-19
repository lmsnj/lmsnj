"""Template & impor Excel Jadwal Ujian (panitia/admin)."""

import io
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from .models import Assessment
from .schedule_excel import COLUMNS, date_label, parse_date, parse_time
from .test_proctoring import ProctoringBase

COL = {column.key: index for index, column in enumerate(COLUMNS, start=1)}


class ScheduleExcelTests(ProctoringBase):
    def setUp(self):
        super().setUp()
        self.empty = Assessment.objects.create(
            teaching_assignment=self.assessment.teaching_assignment,
            title="SAS Kosong",
            due_at=timezone.now() + timedelta(days=3),
        )
        self.day = (timezone.localtime() + timedelta(days=2)).date()

    def template(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get(reverse("assessment-schedule-template"))
        self.assertEqual(response.status_code, 200)
        return load_workbook(io.BytesIO(response.content))

    def upload(self, workbook, dry_run=True, user=None):
        buffer = io.BytesIO()
        workbook.save(buffer)
        self.client.force_authenticate(user or self.admin)
        file = SimpleUploadedFile("jadwal.xlsx", buffer.getvalue())
        data = {"file": file, "dry_run": "true" if dry_run else "false"}
        return self.client.post(reverse("assessment-schedule-import"), data, format="multipart")

    def row_of(self, sheet, assessment):
        for row in range(2, sheet.max_row + 1):
            if sheet.cell(row=row, column=COL["id"]).value == assessment.id:
                return row
        raise AssertionError("baris tidak ditemukan")

    def fill(self, sheet, assessment, **values):
        row = self.row_of(sheet, assessment)
        for key, value in values.items():
            sheet.cell(row=row, column=COL[key], value=value)

    def test_template_lists_school_assessments(self):
        sheet = self.template()["Jadwal"]
        titles = {sheet.cell(row=r, column=COL["title"]).value for r in range(2, sheet.max_row + 1)}
        self.assertTrue({"SAS", "SAS Kosong"} <= titles)
        # Tanggal, jam mulai, jam selesai, durasi, terbitkan = dropdown.
        validated = {
            str(v.sqref).split(":")[0].rstrip("0123456789") for v in sheet.data_validations.dataValidation
        }
        letters = {
            sheet.cell(row=1, column=COL[k]).column_letter
            for k in ("date", "start", "end", "duration", "publish")
        }
        self.assertEqual(letters - validated, set())

    def test_import_schedule_and_publish(self):
        workbook = self.template()
        sheet = workbook["Jadwal"]
        date_text = self.day.strftime("%d/%m/%Y")
        self.fill(
            sheet, self.assessment, date=date_text, start="07.30", end="12:00", duration=90, publish="Ya"
        )
        response = self.upload(workbook)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["summary"], {"total": 1, "valid": 1, "invalid": 0})
        self.assertIn("Durasi: 90 menit", response.data["rows"][0]["changes"])
        self.assessment.refresh_from_db()
        self.assertIsNone(self.assessment.opens_at)  # baru diperiksa

        response = self.upload(workbook, dry_run=False)
        self.assertEqual(response.status_code, 201, response.data)
        self.assessment.refresh_from_db()
        opens = timezone.localtime(self.assessment.opens_at)
        self.assertEqual((opens.date(), opens.hour, opens.minute), (self.day, 7, 30))
        self.assertEqual(timezone.localtime(self.assessment.due_at).hour, 12)
        self.assertEqual(self.assessment.duration_minutes, 90)
        self.assertEqual(self.assessment.scheduled_by, self.admin)

        # Template berikutnya berisi jadwal itu; diunggah ulang tanpa perubahan = ditolak dengan pesan.
        response = self.upload(self.template())
        self.assertEqual(response.status_code, 400)
        self.assertIn("Tidak ada perubahan", str(response.data))

    def test_errors_block_everything(self):
        workbook = self.template()
        sheet = workbook["Jadwal"]
        date_text = self.day.strftime("%d/%m/%Y")
        self.fill(sheet, self.assessment, date=date_text, start="07:30", end="12:00")
        self.fill(sheet, self.empty, date=date_text, start="10:00", publish="Ya")
        response = self.upload(workbook, dry_run=False)
        self.assertEqual(response.status_code, 400)
        errors = {row["title"]: row["errors"] for row in response.data["rows"]}
        self.assertIn("bersamaan", errors["SAS Kosong"][0])
        self.assessment.refresh_from_db()
        self.assertIsNone(self.assessment.opens_at)

        self.fill(sheet, self.empty, end="11:00")
        response = self.upload(workbook)
        errors = {row["title"]: row["errors"] for row in response.data["rows"]}
        self.assertIn("soal", errors["SAS Kosong"][0])  # tanpa soal tidak bisa diterbitkan

    def test_import_settings_like_form(self):
        workbook = self.template()
        sheet = workbook["Jadwal"]
        # Isian sekarang ikut tercetak di template (mis. Tampilkan Kunci = Ya, tanpa KKM).
        row = self.row_of(sheet, self.assessment)
        self.assertEqual(sheet.cell(row=row, column=COL["kkm"]).value, "Tanpa KKM")
        self.assertEqual(sheet.cell(row=row, column=COL["show_answers"]).value, "Ya")
        self.assertEqual(sheet.cell(row=row, column=COL["proctor1"]).value, "Tanpa pengawas")
        # Pengawas = dropdown berisi guru sekolah ("Nama (username)").
        lists = [c.value for c in workbook["Daftar"]["A"]] + [
            c.value for col in workbook["Daftar"].iter_cols(values_only=False) for c in col
        ]
        self.assertIn("budi (budi)", lists)
        self.fill(
            sheet,
            self.assessment,
            kkm=75,
            remedial=2,
            max_violations=3,
            shuffle_questions="Ya",
            lock_device="Ya",
            proctor1="budi (budi)",
            proctor2="SITI",
            instructions="Kerjakan dengan jujur.",
        )
        response = self.upload(workbook, dry_run=False)
        self.assertEqual(response.status_code, 201, response.data)
        self.assessment.refresh_from_db()
        a = self.assessment
        self.assertEqual((a.passing_score, a.remedial_attempts, a.max_violations), (75, 2, 3))
        self.assertTrue(a.shuffle_questions and a.lock_device)
        self.assertEqual(a.instructions, "Kerjakan dengan jujur.")
        self.assertEqual(set(a.proctors.all()), {self.teacher, self.other_teacher})
        self.assertEqual(a.scheduled_by, self.admin)  # terkunci bagi guru

    def test_rules_same_as_form(self):
        workbook = self.template()
        sheet = workbook["Jadwal"]
        self.fill(sheet, self.assessment, remedial=1, proctor1="Orang Lain")  # remedial tanpa KKM
        response = self.upload(workbook)
        errors = " ".join(response.data["rows"][0]["errors"])
        self.assertIn("Pengawas", errors)
        self.fill(sheet, self.assessment, proctor1="Tanpa pengawas")
        response = self.upload(workbook)
        errors = " ".join(response.data["rows"][0]["errors"])
        self.assertIn("KKM", errors)

    def test_teacher_forbidden(self):
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get(reverse("assessment-schedule-template")).status_code, 403)

    def test_parsers(self):
        self.assertEqual(parse_date("16/12/2026").isoformat(), "2026-12-16")
        self.assertEqual(parse_date("Rabu, 16/12/2026").isoformat(), "2026-12-16")
        self.assertEqual(date_label(parse_date("16/12/2026")), "Rabu, 16/12/2026")
        self.assertEqual(parse_date("2026-12-16 00:00:00").isoformat(), "2026-12-16")
        self.assertEqual(parse_time("7.30", "Jam").strftime("%H:%M"), "07:30")
        self.assertEqual(parse_time("07:30:00", "Jam").strftime("%H:%M"), "07:30")
        with self.assertRaises(ValueError):
            parse_time("25:00", "Jam")

    def test_remedial_opens_column(self):
        """Hari remedial lewat Excel: Tanggal & Jam Remedial Dibuka (harus sebelum tenggat remedial)."""
        workbook = self.template()
        sheet = workbook["Jadwal"]
        self.assertEqual(sheet.cell(row=self.row_of(sheet, self.assessment), column=COL["remedial_open_date"]).value,
                         "Langsung setelah nilai keluar")  # fmt: skip
        due = timezone.localtime(self.assessment.due_at) + timedelta(days=5)
        opens = due - timedelta(days=1)
        self.fill(
            sheet,
            self.assessment,
            kkm=75,
            remedial=1,
            remedial_date=date_label(due.date()),
            remedial_time="23:59",
            remedial_open_date=date_label(opens.date()),
            remedial_open_time="07:00",
        )
        response = self.upload(workbook, dry_run=False)
        self.assertEqual(response.status_code, 201, response.data)
        self.assessment.refresh_from_db()
        local = timezone.localtime(self.assessment.remedial_opens_at)
        self.assertEqual((local.date(), local.strftime("%H:%M")), (opens.date(), "07:00"))


class BulkSettingsTests(ProctoringBase):
    def post(self, settings, user=None):
        self.client.force_authenticate(user or self.admin)
        data = {"assessments": [self.assessment.id], "settings": settings}
        return self.client.post(reverse("assessment-bulk-settings"), data, format="json")

    def test_apply_settings(self):
        settings = {"passing_score": 75, "remedial_attempts": 2, "max_violations": 3}
        response = self.post({**settings, "shuffle_questions": True, "proctors": [self.other_teacher.id]})
        self.assertEqual(response.status_code, 200, response.data)
        self.assessment.refresh_from_db()
        a = self.assessment
        self.assertEqual((a.passing_score, a.remedial_attempts, a.max_violations), (75, 2, 3))
        self.assertTrue(a.shuffle_questions)
        self.assertEqual(list(a.proctors.all()), [self.other_teacher])
        self.assertEqual(a.scheduled_by, self.admin)

    def test_rules_and_access(self):
        response = self.post({"remedial_attempts": 1})  # remedial tanpa KKM = ditolak seperti form
        self.assertEqual(response.status_code, 400)
        self.assertIn("KKM", str(response.data))
        self.assertEqual(self.post({"title": "X"}).status_code, 400)  # bukan pengaturan massal
        self.assertEqual(self.post({"passing_score": 70}, user=self.teacher).status_code, 403)
