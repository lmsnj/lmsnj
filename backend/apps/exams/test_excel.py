"""Template & impor Excel kelengkapan syarat kartu ujian."""

import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from openpyxl import load_workbook
from rest_framework import status

from apps.academics.models import Classroom
from apps.accounts.models import Role
from apps.common.testing import default_school

from .models import ExamParticipant, ExamRequirementResult
from .test_requirements import RequirementTestBase
from .tests import YEAR, make_user


class RequirementExcelTests(RequirementTestBase):
    def setUp(self):
        super().setUp()
        self.event.require_homeroom_check = True
        self.event.save()
        self.cici = make_user("cici", Role.STUDENT, classroom=self.tkj, nis="003")
        # Kelas di luar acara (tingkat X) tidak ikut template.
        x = Classroom.objects.create(
            school=default_school(), name="X RPL 1", grade="X", major="RPL", academic_year=YEAR
        )
        make_user("dodi", Role.STUDENT, classroom=x, nis="004")
        self.make_requirements()

    def template(self, user):
        self.client.force_authenticate(user)
        res = self.client.get(reverse("exam-event-import-template", args=[self.event.id]))
        self.assertEqual(res.status_code, status.HTTP_200_OK, getattr(res, "data", None))
        return load_workbook(io.BytesIO(res.content))

    def table(self, workbook):
        rows = list(workbook["Syarat"].iter_rows(values_only=True))
        return rows[0], rows[1:]

    def upload(self, user, workbook, dry_run=True):
        buffer = io.BytesIO()
        workbook.save(buffer)
        self.client.force_authenticate(user)
        file = SimpleUploadedFile("syarat.xlsx", buffer.getvalue())
        url = reverse("exam-event-import-requirements", args=[self.event.id])
        return self.client.post(url, {"file": file, "dry_run": "true" if dry_run else "false"})

    def set_cell(self, workbook, student_name, header_start, value):
        sheet = workbook["Syarat"]
        header = [c.value for c in sheet[1]]
        column = next(i for i, h in enumerate(header, start=1) if str(h).startswith(header_start))
        row = next(
            r for r in range(2, sheet.max_row + 1) if sheet.cell(row=r, column=4).value == student_name
        )
        sheet.cell(row=row, column=column, value=value)

    def test_template_has_only_my_columns_and_classes(self):
        header, rows = self.table(self.template(self.officer))
        self.assertEqual(list(header), ["ID*", "Kelas", "NIS", "Nama", "Lunas Kos Makan Wilayah Pusat"])
        # Petugas: semua kelas acara (XI RPL 1 + XI TKJ 1), bukan kelas X.
        self.assertEqual([r[3] for r in rows], ["Ani", "Budi", "Cici"])
        self.assertEqual({r[4] for r in rows}, {"Belum"})

        header, rows = self.table(self.template(self.homeroom))
        self.assertEqual(
            list(header),
            [
                "ID*",
                "Kelas",
                "NIS",
                "Nama",
                "Persetujuan Wali Kelas",
                "Kehadiran Pembinaan Al-Qur'an (angka, min. 90%)",
            ],
        )
        self.assertEqual([r[3] for r in rows], ["Ani", "Budi"])  # wali: kelasnya saja

        header, _ = self.table(self.template(self.admin))
        self.assertEqual(len(header), 7)  # admin: semua kolom (wali + 2 syarat)

        self.client.force_authenticate(self.other)
        res = self.client.get(reverse("exam-event-import-template", args=[self.event.id]))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_round_trip_import(self):
        workbook = self.template(self.officer)
        self.set_cell(workbook, "Ani", "Lunas Kos", "sudah")
        self.set_cell(workbook, "Budi", "Lunas Kos", "Tidak berlaku")
        res = self.upload(self.officer, workbook)
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(res.data["summary"], {"total": 2, "valid": 2, "invalid": 0})
        self.assertFalse(ExamRequirementResult.objects.exists())  # periksa = belum disimpan

        res = self.upload(self.officer, workbook, dry_run=False)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        kos = self.kos["id"]
        self.assertTrue(ExamRequirementResult.objects.get(requirement_id=kos, student=self.ani).checked)
        self.assertTrue(
            ExamRequirementResult.objects.get(requirement_id=kos, student=self.budi).not_applicable
        )

        # Template berikutnya berisi data terbaru; diunggah lagi tanpa diubah = tidak ada perubahan.
        res = self.upload(self.officer, self.template(self.officer))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("Tidak ada perubahan", str(res.data))

    def test_homeroom_number_and_errors(self):
        workbook = self.template(self.homeroom)
        self.set_cell(workbook, "Ani", "Persetujuan", "Sudah")
        self.set_cell(workbook, "Ani", "Kehadiran", "92,5")
        self.set_cell(workbook, "Budi", "Kehadiran", "sembilan puluh")
        res = self.upload(self.homeroom, workbook, dry_run=False)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        budi = next(r for r in res.data["rows"] if r["full_name"] == "Budi")
        self.assertIn("isi angka", budi["errors"][0])
        self.assertFalse(ExamParticipant.objects.filter(homeroom_checked=True).exists())  # semua atau tidak

        self.set_cell(workbook, "Budi", "Kehadiran", "Tidak berlaku")  # syarat ini tidak mengizinkan
        res = self.upload(self.homeroom, workbook)
        self.assertIn("Tidak berlaku", str(res.data["rows"]))

        self.set_cell(workbook, "Budi", "Kehadiran", 85)
        res = self.upload(self.homeroom, workbook, dry_run=False)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertTrue(ExamParticipant.objects.get(student=self.ani).homeroom_checked)
        result = ExamRequirementResult.objects.get(requirement_id=self.quran["id"], student=self.ani)
        self.assertEqual(float(result.value), 92.5)

    def test_cannot_fill_other_columns_or_unknown_students(self):
        # Admin membuat template berisi semua kolom; petugas mengunggahnya = kolom lain ditolak.
        workbook = self.template(self.admin)
        self.set_cell(workbook, "Ani", "Kehadiran", 95)
        res = self.upload(self.officer, workbook)
        self.assertIn("bukan tugas Anda", str(res.data["rows"]))

        workbook = self.template(self.officer)
        workbook["Syarat"].cell(row=2, column=1, value=999999)
        workbook["Syarat"].cell(row=2, column=5, value="Sudah")
        res = self.upload(self.officer, workbook)
        self.assertIn("tidak ditemukan", str(res.data["rows"]))
