import io
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from django.urls import reverse
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from apps.school_settings.models import SchoolSetting

from .. import grade_form, services, validation
from ..models import ClassMember, ReportGrade, ReportState, ReportStatus, Student
from .helpers import RaporFixture

RULES = {"formative": 30, "sts": 30, "sas": 40, "max_score": 98, "sas_min": 0, "sts_required": True}
D = Decimal


class PureTests(SimpleTestCase):
    def test_final_score_uses_school_formula_and_cap(self):
        self.assertEqual(grade_form.final_score([D(80), D(90)], D(80), D(75), RULES), (80, []))  # 79,5 -> 80
        self.assertEqual(grade_form.final_score([D(100)], D(100), D(100), RULES), (98, []))

    def test_missing_part_is_never_zero(self):
        self.assertEqual(grade_form.final_score([D(80)], None, D(75), RULES), (None, ["STS"]))
        self.assertEqual(grade_form.final_score([], D(80), None, RULES), (None, ["formatif", "SAS"]))
        optional = {**RULES, "sts_required": False}
        self.assertEqual(grade_form.final_score([D(80)], None, D(90), optional), (86, []))  # 85,7

    def test_processed_sas(self):
        self.assertEqual(grade_form.processed_sas(D(100), RULES), 98)
        self.assertEqual(grade_form.processed_sas(D(50), RULES), 50)
        mapped = {**RULES, "sas_min": 70}
        self.assertEqual([grade_form.processed_sas(D(x), mapped) for x in (0, 50, 100)], [70, 84, 98])
        self.assertIsNone(grade_form.processed_sas(None, RULES))

    def test_parse_number(self):
        self.assertEqual(grade_form.parse_number("85,5"), D("85.5"))
        self.assertIsNone(grade_form.parse_number(" "))
        for bad in ("abc", 101, "-1", "nan"):
            with self.assertRaises(ValueError):
                grade_form.parse_number(bad)


class GradeFormTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama", order=1, teacher=self.guru)
        self.mtk = self.make_curriculum("MTK", "Matematika", order=2, teacher=self.other_teacher)
        self.students = []
        for number, name in enumerate(["Ani", "Budi", "Cici"], start=1):
            student = Student.objects.create(school=self.school, full_name=name)
            ClassMember.objects.create(
                school=self.school, class_group=self.group, student=student, number=number
            )
            self.students.append(student)
        ReportGrade.objects.create(
            school=self.school, student=self.students[0], curriculum=self.pai, term=self.term,
            class_group=self.group, score=100, lms_score=100, source="lms",
        )  # fmt: skip
        self.client.force_authenticate(self.guru)

    def download(self, **params):
        res = self.client.get(reverse("rpt-grade-form-download"), params)
        self.assertEqual(res.status_code, 200, getattr(res, "data", ""))
        return load_workbook(io.BytesIO(res.content))

    def upload(self, workbook, dry_run=False):
        buffer = io.BytesIO()
        workbook.save(buffer)
        return self.client.post(
            reverse("rpt-grade-form-import"),
            {"file": SimpleUploadedFile("form.xlsx", buffer.getvalue()), "dry_run": str(dry_run).lower()},
            format="multipart",
        )

    def score(self, student):
        return ReportGrade.objects.filter(student=student, curriculum=self.pai).first()

    def test_teacher_gets_only_own_subjects_with_original_sas(self):
        res = self.client.get(reverse("rpt-grade-form"))
        self.assertEqual([s["name"] for s in res.data["subjects"]], ["Pendidikan Agama"])
        self.assertEqual(res.data["subjects"][0]["students"], 3)
        workbook = self.download()
        self.assertEqual(workbook.sheetnames, ["Petunjuk", "X-RPL PAI"])
        sheet = workbook["X-RPL PAI"]
        self.assertEqual([sheet[f"B{r}"].value for r in (8, 9, 10)], ["Ani", "Budi", "Cici"])
        self.assertEqual((sheet["T8"].value, sheet["T9"].value), (100, None))

    def test_upload_saves_capped_scores_and_skips_incomplete(self):
        workbook = self.download()
        sheet = workbook["X-RPL PAI"]
        sheet["C8"], sheet["L8"] = 100, 100  # SAS dari LMS 100 -> dibatasi 98
        sheet["C9"], sheet["M9"] = "80,5", 90  # STS kosong
        res = self.upload(workbook, dry_run=True)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(self.score(self.students[0]).score, 100)  # periksa saja, belum disimpan
        res = self.upload(workbook)
        item = res.data["sheets"][0]
        self.assertEqual((item["ready"], item["empty"], item["incomplete"]), (1, 1, ["Budi (STS)"]))
        grade = self.score(self.students[0])
        self.assertEqual((grade.score, grade.lms_score, grade.source), (98, 100, "form"))
        self.assertTrue(grade.is_overridden)  # tidak ditimpa tarik ulang dari LMS
        self.assertIsNone(self.score(self.students[1]))

    def test_optional_sts_follows_school_setting(self):
        SchoolSetting.objects.create(school=self.school, scope="school", key="rapor.sts_wajib", value=False)
        workbook = self.download()
        sheet = workbook["X-RPL PAI"]
        sheet["C9"], sheet["M9"] = 80, 90
        self.assertEqual(self.upload(workbook).status_code, 200)
        self.assertEqual(self.score(self.students[1]).score, 86)

    def test_one_wrong_cell_saves_nothing(self):
        workbook = self.download()
        sheet = workbook["X-RPL PAI"]
        sheet["C8"], sheet["L8"] = 80, 80
        sheet["C9"], sheet["L9"], sheet["M9"] = 800, 80, 80
        sheet["B10"] = "Budi"
        res = self.upload(workbook)
        self.assertEqual(res.status_code, 400)
        text = " ".join(res.data["records"])
        self.assertIn("baris 9", text)
        self.assertIn("seharusnya Cici", text)
        self.assertEqual(self.score(self.students[0]).score, 100)

    def test_other_teacher_cannot_upload_and_admin_must_choose_subject(self):
        workbook = self.download()
        self.client.force_authenticate(self.other_teacher)
        res = self.upload(workbook)
        self.assertEqual(res.status_code, 400)
        self.assertIn("tidak dapat mengisi", res.data["records"][0])
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(reverse("rpt-grade-form-download")).status_code, 400)
        self.assertIn("X-RPL PAI", self.download(subject=self.pai.subject_id).sheetnames)
        self.client.force_authenticate(self.wali)  # wali kelas bukan guru mapel
        self.assertEqual(self.client.get(reverse("rpt-grade-form-download")).status_code, 400)

    def test_locked_class_is_skipped(self):
        workbook = self.download()
        workbook["X-RPL PAI"]["C8"], workbook["X-RPL PAI"]["L8"] = 80, 80
        ReportStatus.objects.create(
            school=self.school, class_group=self.group, term=self.term, state=ReportState.SUBMITTED
        )
        res = self.upload(workbook)
        self.assertTrue(res.data["sheets"][0]["locked"])
        self.assertEqual(self.score(self.students[0]).score, 100)

    def test_unknown_file_is_rejected(self):
        workbook = self.download()
        del workbook["X-RPL PAI"]
        self.assertIn("bukan Form Nilai Guru", self.upload(workbook).data["records"][0])

    def test_validation_warns_above_max_but_not_for_form_scores(self):
        codes = [i["code"].split(":")[0] for i in validation.check(self.group, self.term)]
        self.assertIn("above_max", codes)
        workbook = self.download()
        workbook["X-RPL PAI"]["C8"], workbook["X-RPL PAI"]["L8"] = 80, 80
        self.upload(workbook)
        codes = [i["code"].split(":")[0] for i in validation.check(self.group, self.term)]
        self.assertNotIn("above_max", codes)
        self.assertNotIn("overridden", codes)
