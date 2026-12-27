import io
import os
from datetime import date, datetime
from pathlib import Path
from unittest import skipUnless

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from django.urls import reverse
from openpyxl import Workbook, load_workbook
from rest_framework.test import APITestCase

from apps.accounts.models import Role
from apps.monitoring.models import LeadershipAccess

from .. import student_import, students
from ..models import ClassGroup, ClassMember, Student
from .helpers import YEAR, RaporFixture, make_user

TOP = ["NO", "NAMA PESERTA DIDIK", "NOMOR INDUK", "NISN", "TEMPAT, TANGGAL LAHIR", None, "JENIS KELAMIN",
       "AGAMA", "STATUS DALAM KELUARGA", "ANAK KE", "ALAMAT PESERTA DIDIK", "NOMOR TELEPON RUMAH",
       "SEKOLAH ASAL", "DITERIMA DI SEKOLAH INI", None, "NAMA ORANG TUA", None, "ALAMAT ORANG TUA",
       "NOMOR TELEPON ORANG TUA", "PEKERJAAN ORANG TUA", None, "WALI", None, None, None]  # fmt: skip
SUB = [None, None, None, None, "TEMPAT", "TANGGAL", None, None, None, None, None, None, None, "DI KELAS",
       "PADA TANGGAL", "AYAH", "IBU", None, None, "AYAH", "IBU", "NAMA", "ALAMAT", "TELEPON", "PEKERJAAN"]  # fmt: skip


def student_row(no, name, nis, nisn, **extra):
    row = [no, name, nis, nisn, "Probolinggo", datetime(2009, 5, 12), "L", "Islam", "Anak Kandung", 1,
           "Jl. Contoh", "081234567890", "SMP Contoh", "X", "15-07-2025", "Ayah " + name, "Ibu " + name,
           "Jl. Contoh", "0812 3456 7891", "Petani", "Ibu Rumah Tangga", "", "", "", ""]  # fmt: skip
    for index, value in extra.items():
        row[int(index[1:])] = value
    return row


def workbook_file(sheets):
    """sheets: {judul: [baris data]} dengan judul dua tingkat & baris nomor kolom seperti file asli."""
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, rows in sheets.items():
        sheet = workbook.create_sheet(title)
        sheet.append(["DATA PESERTA DIDIK"])
        sheet.append([f"KELAS {title}"])
        sheet.append(TOP)
        sheet.append(SUB)
        sheet.append(list(range(1, len(TOP) + 1)))
        for row in rows:
            sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return SimpleUploadedFile("data.xlsx", buffer.getvalue())


# Kasus file X-RPL: dua NISN dipakai 2 siswa (salah satunya tersimpan sebagai ANGKA sehingga nol di
# depan hilang), dan nomor induk 9925 dipakai 3 siswa.
X_RPL = [
    student_row(1, "Ahmad", "3421", "0100000131"),
    student_row(2, "Bayu", "3422", 100000132),
    student_row(3, "Candra", "3423", "0100000132"),
    student_row(4, "Dimas", "3424", "0100000536"),
    student_row(5, "Eko", "9925", "0100000536"),
    student_row(6, "Fajar", "9925", "0101111111"),
    student_row(7, "Galih", "9925", "0102222222"),
    student_row(8, "Hadi", "3428", "0103333333", c5="31-02-2009"),
]


class CleaningTests(SimpleTestCase):
    def test_nisn_restores_leading_zero(self):
        self.assertEqual(students.clean_nisn(100000132), "0100000132")
        self.assertEqual(students.clean_nisn(100000132.0), "0100000132")
        self.assertEqual(students.clean_nisn("'0100000132"), "0100000132")
        with self.assertRaises(ValueError):
            students.clean_nisn("12345")

    def test_dates_and_phone_and_gender(self):
        self.assertEqual(students.clean_date("12 Mei 2009"), date(2009, 5, 12))
        self.assertEqual(students.clean_date("12/05/2009"), date(2009, 5, 12))
        self.assertEqual(students.clean_date(datetime(2009, 5, 12, 0, 0)), date(2009, 5, 12))
        for bad in ("31-02-2009", "12 Mai 2009", "kemarin"):
            with self.subTest(bad), self.assertRaises(ValueError):
                students.clean_date(bad)
        self.assertEqual(students.clean_phone("0812-3456 7890"), "081234567890")
        self.assertEqual(students.clean_phone("+62 812 3456 7890"), "+6281234567890")
        with self.assertRaises(ValueError):
            students.clean_phone("12ab")
        self.assertEqual(students.clean_gender("Perempuan"), "P")

    def test_classify_headers(self):
        cases = {
            "NAMA PESERTA DIDIK": "full_name",
            "NOMOR INDUK": "nis",
            "NIS": "nis",
            "NISN": "nisn",
            "TEMPAT, TANGGAL LAHIR TEMPAT": "birth_place",
            "TEMPAT, TANGGAL LAHIR TANGGAL": "birth_date",
            "TEMPAT, TANGGAL LAHIR": "birth_place_date",
            "L/P": "gender",
            "DITERIMA DI SEKOLAH INI DI KELAS": "accepted_grade",
            "DITERIMA DI SEKOLAH INI PADA TANGGAL": "accepted_date",
            "NAMA ORANG TUA AYAH": "father_name",
            "PEKERJAAN ORANG TUA IBU": "mother_job",
            "NOMOR TELEPON ORANG TUA": "parent_phone",
            "WALI TELEPON": "guardian_phone",
            "WALI NAMA": "guardian_name",
            "NO": None,
        }
        for label, expected in cases.items():
            with self.subTest(label):
                self.assertEqual(student_import.classify(label), expected)

    def test_split_birth(self):
        self.assertEqual(
            student_import.split_birth("Probolinggo, 12 Mei 2009"), ("Probolinggo", date(2009, 5, 12))
        )


# Judul SATU tingkat seperti file DATA PESERTA DIDIK asli: "NOMOR TELEPON" muncul tiga kali.
FLAT = ["NO", "NAMA LENGKAP", "NOMOR INDUK", "NISN", "TEMPAT", " TANGGAL LAHIR", "JENIS KELAMIN", "AGAMA",
        "STATUS DALAM KELUARGA", "ANAK KE-", "ALAMAT PESERTA DIDIK", "NOMOR TELEPON", "SEKOLAH ASAL",
        "DITERIMA DI KELAS", "DITERIMA PADA TANGGAL", "NAMA AYAH", "NAMA IBU", "ALAMAT ORANGTUA", "NOMOR TELEPON",
        "PEKERJAAN AYAH", "PEKERJAAN IBU", "NAMA WALI ", "ALAMAT WALI", "NOMOR TELEPON", "PEKERJAAN WALI"]  # fmt: skip


def flat_row(no, name, nis, nisn):
    return [no, name, nis, nisn, "Pasuruan", "06 Agustus 2010", "Laki", "Islam", "Anak Kandung", 0,
            "Kab. Pasuruan", "+6281200000057", "SMP", "X", "01 Juli 2025", "Ayah", "Ibu", "Kab. Pasuruan",
            6281200000034, "Wiraswasta", "Pekerjaan Tidak Tetap", "-", "-", "-", "-"]  # fmt: skip


class FlatHeaderTests(SimpleTestCase):
    def sheet(self, rows):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "X-RPL"
        sheet.append(["DATA PESERTA DIDIK"])
        sheet.append([])
        sheet.append(FLAT)
        sheet.append([1, 2, 3, 4, None] + list(range(5, 25)))
        for row in rows:
            sheet.append(row)
        return sheet

    def test_repeated_phone_columns_blank_marks_and_nis_suffix(self):
        columns, rows, _ = student_import.read_sheet(self.sheet([
            flat_row(1, "Ahmad", "9925/025.104", "0090000088"),
            flat_row(2, "Wildan", "9925/025.102", "0100000536"),
            flat_row(3, "Zahid", "9925/025.103", "3090000409"),
        ]))  # fmt: skip
        self.assertEqual(len(columns), 24)
        values = rows[0].values
        self.assertEqual((values["phone"], values["parent_phone"]), ("+6281200000057", "6281200000034"))
        self.assertEqual(
            (values["guardian_name"], values["guardian_phone"], values["child_order"]), ("", "", None)
        )
        self.assertEqual((values["gender"], values["nis"]), ("L", "9925/025.104"))
        groups = student_import.mark_duplicates(rows, None)
        # bagian sebelum "/" boleh sama: nomor induk yang unik adalah teks lengkapnya
        self.assertEqual(groups, [])


SAMPLE_DIR = os.environ.get("RAPOR_SAMPLE_DIR", "")


@skipUnless(
    SAMPLE_DIR and Path(SAMPLE_DIR).is_dir(), "Set RAPOR_SAMPLE_DIR ke folder file contoh (tidak di-commit)."
)
class RealSampleTests(SimpleTestCase):
    """Uji dengan file DATA PESERTA DIDIK asli (data pribadi, disimpan di luar repo)."""

    def test_x_rpl_sheet(self):
        path = next(Path(SAMPLE_DIR).glob("DATA PESERTA DIDIK*.xlsx"))
        sheet = load_workbook(path, data_only=True)["X-RPL"]
        columns, rows, _ = student_import.read_sheet(sheet)
        self.assertEqual(len(columns), 24)
        groups = {
            (g["field"], g["value"]): len(g["rows"]) for g in student_import.mark_duplicates(rows, None)
        }
        self.assertEqual(groups, {("nisn", "0100000132"): 2, ("nisn", "0100000536"): 2})


class ImportTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        self.client.force_authenticate(self.admin)

    def post(self, book, **data):
        return self.client.post(
            reverse("rpt-student-import"), {"file": workbook_file(book), **data}, format="multipart"
        )

    def test_x_rpl_duplicates_detected_and_not_saved(self):
        res = self.post({"X-RPL": X_RPL}, dry_run="true")
        self.assertEqual(res.status_code, 200, res.data)
        duplicates = {(d["field"], d["value"]): len(d["rows"]) for d in res.data["duplicates"]}
        self.assertEqual(
            duplicates, {("nisn", "0100000132"): 2, ("nisn", "0100000536"): 2, ("nis", "9925"): 3}
        )
        by_name = {r["full_name"]: r for r in res.data["rows"]}
        self.assertEqual(by_name["Ahmad"]["action"], "created")
        for name in ("Bayu", "Candra", "Dimas", "Eko", "Fajar", "Galih"):
            self.assertEqual(by_name[name]["action"], "error", name)
        self.assertIn("Tanggal Lahir", by_name["Hadi"]["errors"][0])
        self.assertEqual(res.data["summary"]["created"], 1)
        self.assertEqual(res.data["summary"]["errors"], 7)
        self.assertEqual(Student.objects.count(), 0)  # periksa saja

        res = self.post({"X-RPL": X_RPL}, dry_run="false")
        self.assertEqual(list(Student.objects.values_list("full_name", flat=True)), ["Ahmad"])

    def test_columns_mapped_and_rows_updated_not_duplicated(self):
        rows = [student_row(1, "Ahmad", "3421", "0100000131")]
        res = self.post({"X-RPL": rows}, dry_run="false")
        self.assertEqual(res.data["sheets"][0]["missing_columns"], [])
        ahmad = Student.objects.get()
        self.assertEqual(ahmad.birth_date, date(2009, 5, 12))
        self.assertEqual(ahmad.accepted_date, date(2025, 7, 15))
        self.assertEqual(ahmad.father_name, "Ayah Ahmad")
        self.assertEqual(ahmad.mother_job, "Ibu Rumah Tangga")
        self.assertEqual(ahmad.parent_phone, "081234567891")
        # impor ulang: cocok lewat NISN, kosong di file tidak menghapus isi lama
        rows = [student_row(1, "Ahmad", "3421", "0100000131", c7="")]
        res = self.post({"X-RPL": rows}, dry_run="false")
        self.assertEqual(res.data["summary"]["skipped"], 1)
        rows = [student_row(1, "Ahmad", "3421", "0100000131", c12="SMP Lain")]
        res = self.post({"X-RPL": rows}, dry_run="false")
        self.assertEqual(res.data["summary"]["updated"], 1)
        self.assertEqual(Student.objects.get().religion, "Islam")

    def test_clash_with_existing_student_rejected(self):
        Student.objects.create(school=self.school, full_name="Lama", nis="3421", nisn="0100000000")
        res = self.post({"X-RPL": [student_row(1, "Ahmad", "3421", "0100000131")]}, dry_run="false")
        self.assertEqual(res.data["rows"][0]["action"], "error")
        self.assertIn("Lama", res.data["rows"][0]["errors"][0])

    def test_links_account_and_adds_to_class_group_by_sheet_name(self):
        account = make_user("ahmad", Role.STUDENT, nis="3421")
        res = self.post(
            {
                "X-RPL": [student_row(1, "Ahmad", "3421", "0100000131")],
                "LAIN": [student_row(1, "Zaki", "9", "0109999999")],
            },
            dry_run="false",
            academic_year=YEAR,
            sheets="X-RPL",
        )
        self.assertEqual(res.data["summary"]["members_added"], 1)
        ahmad = Student.objects.get()
        self.assertEqual(ahmad.user, account)
        self.assertTrue(ClassMember.objects.filter(class_group=self.group, student=ahmad).exists())

    def test_import_requires_operator(self):
        self.client.force_authenticate(self.wali)
        self.assertEqual(self.post({"X-RPL": X_RPL}).status_code, 403)

    def test_template_columns(self):
        res = self.client.get(reverse("rpt-student-import-template"))
        self.assertEqual(res.status_code, 200)
        from openpyxl import load_workbook

        sheet = load_workbook(io.BytesIO(res.content)).active
        header = [c.value for c in sheet[3]]
        self.assertEqual(len(header), 25)  # No + 24 kolom
        self.assertEqual(sheet.title, "X-RPL")
        columns, _, _ = student_import.read_sheet(sheet)
        self.assertEqual(sorted(columns), sorted(students.FIELD_NAMES))


class StudentApiTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        self.ani = Student.objects.create(
            school=self.school,
            full_name="Ani",
            nis="1",
            nisn="0100000001",
            address="Rahasia",
            father_name="Pak A",
        )
        self.budi = Student.objects.create(school=self.school, full_name="Budi", nis="2", nisn="0100000002")
        ClassMember.objects.create(school=self.school, class_group=self.group, student=self.ani, number=1)

    def test_form_rejects_duplicates_with_names(self):
        self.client.force_authenticate(self.admin)
        res = self.client.post(
            reverse("rpt-student-list"), {"full_name": "Citra", "nisn": "0100000001", "nis": "2"}
        )
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("Ani", res.data["nisn"][0])
        self.assertIn("Budi", res.data["nis"][0])
        res = self.client.post(
            reverse("rpt-student-list"), {"full_name": "Citra", "nisn": "123", "birth_date": "31-02-2009"}
        )
        self.assertEqual(set(res.data), {"nisn", "birth_date"})
        res = self.client.post(
            reverse("rpt-student-list"), {"full_name": "Citra", "nisn": "0100000003", "gender": "P"}
        )
        self.assertEqual(res.status_code, 201, res.data)

    def names(self, user, **params):
        self.client.force_authenticate(user)
        return {
            r["full_name"]: r for r in self.client.get(reverse("rpt-student-list"), params).data["results"]
        }

    def test_private_data_only_for_operator_and_homeroom(self):
        lead = make_user("waka1", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=lead, position="waka_kurikulum")
        rows = self.names(lead)  # pimpinan: semua siswa, tanpa data pribadi
        self.assertEqual(set(rows), {"Ani", "Budi"})
        self.assertNotIn("address", rows["Ani"])
        rows = self.names(self.wali)
        self.assertEqual(rows["Ani"]["address"], "Rahasia")
        self.assertEqual(rows["Ani"]["class_group_name"], "X-RPL")
        res = self.client.get(reverse("rpt-student-detail", args=[self.ani.pk]))
        self.assertEqual(res.data["history"][0]["name"], "X-RPL")
        self.assertEqual(
            self.client.patch(
                reverse("rpt-student-detail", args=[self.ani.pk]), {"religion": "x"}
            ).status_code,
            403,
        )

    def test_teacher_only_sees_own_homeroom_groups(self):
        other = ClassGroup.objects.create(
            school=self.school, academic_year=YEAR, name="X-TKJ", grade="X", program=self.program,
            homeroom_teacher=self.other_teacher, classroom=None,
        )  # fmt: skip
        ClassMember.objects.create(school=self.school, class_group=other, student=self.budi, number=1)
        self.assertEqual(set(self.names(self.wali)), {"Ani"})
        self.assertEqual(self.names(self.wali, class_group=other.pk), {})
        self.assertEqual(self.names(self.guru), {})  # guru mapel bukan wali kelas
        self.assertEqual(set(self.names(self.admin)), {"Ani", "Budi"})
        self.client.force_authenticate(self.wali)
        self.assertEqual(self.client.get(reverse("rpt-student-detail", args=[self.budi.pk])).status_code, 404)

        url = "/api/rapor/class-groups/"
        self.assertEqual([g["name"] for g in self.client.get(url).data], ["X-RPL"])
        self.assertEqual(self.client.get(f"{url}{other.pk}/members/").status_code, 404)
        self.client.force_authenticate(self.guru)
        self.assertEqual(self.client.get(url).data, [])
        self.client.force_authenticate(self.admin)
        self.assertEqual(len(self.client.get(url).data), 2)

    def test_link_account_validation(self):
        self.client.force_authenticate(self.admin)
        account = make_user("ani", Role.STUDENT)
        url = reverse("rpt-student-detail", args=[self.ani.pk])
        self.assertEqual(self.client.patch(url, {"user": self.guru.pk}).status_code, 400)
        self.assertEqual(self.client.patch(url, {"user": account.pk}).status_code, 200)
        res = self.client.patch(reverse("rpt-student-detail", args=[self.budi.pk]), {"user": account.pk})
        self.assertIn("Ani", str(res.data["user"]))

    def test_academic_year_filter(self):
        old = ClassGroup.objects.create(
            school=self.school, academic_year="2020/2021", name="ROMBEL LAMA", grade=self.group.grade,
            program=self.group.program,
        )  # fmt: skip
        ClassMember.objects.create(school=self.school, class_group=old, student=self.ani, number=1)
        self.client.force_authenticate(self.admin)

        def rows(**params):
            data = self.client.get(reverse("rpt-student-list"), params).data["results"]
            return [(row["full_name"], row["class_group_name"]) for row in data]

        # nama rombel mengikuti tahun ajaran yang dipilih, bukan selalu rombel terbaru
        self.assertEqual(rows(academic_year="2020/2021"), [(self.ani.full_name, "ROMBEL LAMA")])
        self.assertEqual(rows(academic_year=YEAR), [(self.ani.full_name, self.group.name)])
        self.assertEqual(rows(class_group=old.id), [(self.ani.full_name, "ROMBEL LAMA")])
        self.assertEqual(rows(academic_year="2019/2020"), [])

    def test_filters(self):
        self.client.force_authenticate(self.admin)
        res = self.client.get(reverse("rpt-student-list"), {"without_group_in": YEAR})
        self.assertEqual([r["full_name"] for r in res.data["results"]], ["Budi"])
        res = self.client.get(reverse("rpt-student-list"), {"search": "0100000002"})
        self.assertEqual(res.data["count"], 1)


class IncompleteStudentTests(RaporFixture, APITestCase):
    """Siswa dari akun LMS yang nomor induknya kosong / berisi NISN tidak boleh tercatat dua kali."""

    def setUp(self):
        self.make_base()

    def run_file(self, *rows):
        return student_import.run_import(self.school, workbook_file({"X-RPL": list(rows)}), dry_run=False)

    def test_matched_by_name(self):
        Student.objects.create(school=self.school, full_name="Siswa Satu")
        Student.objects.create(school=self.school, full_name="Siswa Dua", nis="0000000012")
        Student.objects.create(school=self.school, full_name="M.contoh Siswa", nis="9003/099.003")
        result = self.run_file(
            student_row(1, "Siswa Satu", "9001/099.001", "0000000011"),
            student_row(2, "Siswa Dua", "9002/099.002", "0000000012"),
            student_row(3, "M. Contoh Siswa", "9003/099.003", "0000000013"),
        )
        self.assertEqual((result["summary"]["updated"], result["summary"]["created"]), (3, 0))
        self.assertEqual(Student.objects.filter(school=self.school).count(), 3)

    def test_same_name_with_other_number_stays_separate(self):
        Student.objects.create(school=self.school, full_name="Siswa Satu", nis="1111/020.001")
        result = self.run_file(student_row(1, "Siswa Satu", "9001/099.001", "0000000011"))
        self.assertEqual(result["summary"]["created"], 1)
