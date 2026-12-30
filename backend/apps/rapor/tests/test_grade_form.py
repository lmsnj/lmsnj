import io
from datetime import datetime
from decimal import Decimal
from importlib import import_module

from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from apps.academics.models import TeachingAssignment
from apps.accounts.models import Role
from apps.assessments.models import Assessment, Attempt, Question
from apps.school_settings.models import SchoolSetting

from .. import grade_form, services, validation
from ..models import ClassMember, ReportGrade, ReportState, ReportStatus, Student, TeacherScore
from .helpers import RaporFixture, make_user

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


class GradeFormBase(RaporFixture, APITestCase):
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


class GradeFormTests(GradeFormBase):
    def test_teacher_gets_only_own_subjects_with_original_sas(self):
        res = self.client.get(reverse("rpt-grade-form"))
        self.assertEqual([s["name"] for s in res.data["subjects"]], ["Pendidikan Agama"])
        self.assertEqual(res.data["subjects"][0]["students"], 3)
        workbook = self.download()
        self.assertEqual(workbook.sheetnames, ["Petunjuk", "X-RPL PAI"])
        sheet = workbook["X-RPL PAI"]
        self.assertEqual([sheet[f"B{r}"].value for r in (8, 9, 10)], ["Ani", "Budi", "Cici"])
        self.assertEqual((sheet["T8"].value, sheet["T9"].value), (100, None))

    def test_form_explains_hardskill_and_softskill(self):
        workbook = self.download()
        guide = " ".join(str(c.value) for (c,) in workbook["Petunjuk"].iter_rows(max_col=1) if c.value)
        for text in (
            "Formatif Hardskill 1-8",
            "A = Karakter Moral: religius",
            "D = Kerja Sama & Komunikasi",
            "5 = Sangat Baik: selalu",
            "Softskill boleh dikosongkan",
        ):
            self.assertIn(text, guide)
        sheet = workbook["X-RPL PAI"]
        self.assertEqual(sheet["O7"].value, "A\nKarakter Moral")
        self.assertIn(
            'CHOOSE(ROUND(AVERAGE(O8:R8),0),"Sangat Kurang","Kurang","Cukup","Baik"', sheet["S8"].value
        )
        self.assertEqual(sheet["S7"].value, "RERATA")
        self.assertEqual(sheet["C6"].value, "FORMATIF HARDSKILL (0-100)")

    def test_softskill_aspects_follow_school_setting(self):
        rows = [{"label": f"Aspek {n}", "text": "contoh" if n == 1 else ""} for n in range(1, 5)]
        SchoolSetting.objects.create(school=self.school, scope="school", key="rapor.softskill", value=rows)
        workbook = self.download()
        guide = [str(c.value) for (c,) in workbook["Petunjuk"].iter_rows(max_col=1) if c.value]
        self.assertIn("      A = Aspek 1: contoh.", guide)
        self.assertIn("      D = Aspek 4.", guide)
        self.assertEqual(workbook["X-RPL PAI"]["R7"].value, "D\nAspek 4")

    def make_exam(self, title="SAS Genap Pendidikan Agama"):
        assignment, _ = TeachingAssignment.objects.get_or_create(
            teacher=self.guru, subject=self.pai.subject, classroom=self.classroom
        )
        exam = Assessment.objects.create(
            teaching_assignment=assignment, title=title, is_published=True, passing_score=70, remedial_attempts=1,
            due_at=timezone.make_aware(datetime(2026, 6, 10)),
        )  # fmt: skip
        Question.objects.create(
            assessment=exam, text="Soal", choices=["A", "B"], correct_choice=0, points=100
        )
        return exam

    def make_attempts(self, exam, student, *scores):
        if student.user is None:
            student.user = make_user(f"siswa{student.id}", Role.STUDENT, classroom=self.classroom)
            student.save()
        for number, score in enumerate(scores, start=1):
            Attempt.objects.create(
                assessment=exam, student=student.user, number=number, score=score, submitted_at=timezone.now()
            )

    def test_original_sas_comes_from_exam_without_pulling_first(self):
        exam = self.make_exam()
        self.make_attempts(exam, self.students[1], 40, 90)  # lulus remedial = KKM 70
        self.make_attempts(exam, self.students[2], None)  # esai belum dinilai
        self.make_attempts(self.make_exam("Kuis sasaran belajar"), self.students[1], 10)  # bukan SAS
        workbook = self.download()
        sheet = workbook["X-RPL PAI"]
        self.assertEqual([sheet[f"T{r}"].value for r in (8, 9, 10)], [100, 40, None])
        self.assertEqual([sheet[f"V{r}"].value for r in (8, 9, 10)], [None, 70, None])
        self.assertIn("2 dari 3 siswa", sheet["L5"].value)
        self.assertIsNone(self.score(self.students[1]))  # mengunduh tidak menyimpan nilai
        sheet["C9"], sheet["L9"] = 80, 80
        self.assertEqual(self.upload(workbook).status_code, 200)
        self.assertEqual(self.score(self.students[1]).score, 76)  # 0,3x80 + 0,3x80 + 0,4x70

    def test_sas_follows_weight_words_and_missing_exam_is_explained(self):
        exam = self.make_exam("Ujian Akhir PAI")
        self.make_attempts(exam, self.students[1], 85)
        sheet = self.download()["X-RPL PAI"]
        self.assertIsNone(sheet["T9"].value)
        ReportGrade.objects.all().delete()
        self.assertIn("tidak ditemukan", self.download()["X-RPL PAI"]["L5"].value)
        self.pai.weights = [{"label": "SAS", "title_contains": "Ujian Akhir", "weight": 100}]
        self.pai.save()
        self.assertEqual(self.download()["X-RPL PAI"]["T9"].value, 85)

    def test_form_downloaded_before_remedial_column_still_works(self):
        workbook = self.download()
        sheet = workbook["X-RPL PAI"]
        sheet.unmerge_cells("V6:V7")
        sheet.delete_cols(22)
        sheet["C8"], sheet["L8"] = 80, 80
        self.assertEqual(self.upload(workbook).status_code, 200)
        self.assertEqual(self.score(self.students[0]).score, 87)  # 24 + 24 + 0,4x98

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


class TwoTeacherTests(GradeFormBase):
    """Mapel dengan dua guru (RPT-C09): keduanya pengampu di kelas LMS."""

    def setUp(self):
        super().setUp()
        TeachingAssignment.objects.create(
            teacher=self.other_teacher, subject=self.pai.subject, classroom=self.classroom
        )
        self.team = TeachingAssignment.objects.create(
            teacher=self.guru, subject=self.pai.subject, classroom=self.classroom
        )

    def fill(self, teacher, value, rows=(8,), dry_run=False):
        """Semua komponen = `value`, jadi nilai akhirnya juga `value`."""
        self.client.force_authenticate(teacher)
        workbook = self.download(subject=self.pai.subject_id)
        for row in rows:
            for column in "CLM":
                workbook["X-RPL PAI"][f"{column}{row}"] = value
        res = self.upload(workbook, dry_run)
        self.assertEqual(res.status_code, 200, res.data)
        return res.data["sheets"][0]["scores"]

    def test_sheet_says_every_teacher_may_fill(self):
        sheet = self.download()["X-RPL PAI"]
        self.assertIn("diampu 2 guru: SEMUA boleh mengisi", sheet["A3"].value)
        self.team.delete()
        self.client.force_authenticate(self.other_teacher)
        self.assertIsNone(self.download()["X-RPL PAI"]["A3"].value)

    def test_average_when_both_fill_and_single_score_when_one_fills(self):
        self.fill(self.guru, 80, rows=(8, 9))
        self.assertEqual(self.score(self.students[0]).score, 80)
        preview = self.fill(self.other_teacher, 91, dry_run=True)[0]
        self.assertEqual((preview["score"], preview["own"]), (86, 91))  # 85,5 -> 86
        self.assertEqual(preview["others"], [{"teacher": "Guru1", "score": 80}])
        self.assertEqual(self.score(self.students[0]).score, 80)  # periksa saja
        self.fill(self.other_teacher, 91)
        self.assertEqual(self.score(self.students[0]).score, 86)
        self.assertEqual(self.score(self.students[1]).score, 80)  # hanya guru1
        self.fill(self.other_teacher, 70)  # unggah ulang mengganti nilainya sendiri
        self.assertEqual(self.score(self.students[0]).score, 75)
        res = self.client.get(reverse("rpt-grade-form"))
        counts = {s["id"]: s["from_form"] for s in res.data["subjects"]}
        self.assertEqual(counts[self.pai.subject_id], 1)  # isian guru2 saja

    def save_cell(self, **record):
        res = self.client.put(
            reverse("rpt-grades"),
            {"class_group": self.group.id, "term": self.term.id,
             "records": [{"student": self.students[0].id, "curriculum": self.pai.id, **record}]},
            format="json",
        )  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)

    def test_clearing_removes_teacher_scores_and_typed_score_is_final(self):
        self.fill(self.guru, 80)
        self.fill(self.other_teacher, 90)
        self.save_cell(score=88)
        self.assertEqual(self.score(self.students[0]).score, 88)
        self.client.force_authenticate(self.guru)
        typed = self.fill(self.guru, 80, dry_run=True)[0]["typed"]
        self.assertEqual(typed, {"by": "Guru2", "score": 88})
        self.save_cell(score=None)
        self.assertFalse(TeacherScore.objects.exists())
        self.fill(self.other_teacher, 90)
        self.assertEqual(self.score(self.students[0]).score, 90)

    def test_migration_keeps_scores_uploaded_before_the_table_existed(self):
        self.fill(self.guru, 80)
        TeacherScore.objects.all().delete()
        import_module("apps.rapor.migrations.0015_nilai_per_guru").copy_form_scores(apps, None)
        self.fill(self.other_teacher, 90)
        self.assertEqual(self.score(self.students[0]).score, 85)

    def test_curriculum_teacher_who_does_not_teach_the_class_cannot_fill(self):
        """RPT-C10: guru struktur kurikulum hanya pengganti jika kelas belum punya pengampu di LMS."""
        self.client.force_authenticate(self.guru)
        workbook = self.download()
        self.assertEqual(workbook["X-RPL PAI"]["A5"].value, "GURU : Guru1 / Guru2")
        self.team.delete()
        workbook["X-RPL PAI"]["C8"], workbook["X-RPL PAI"]["L8"] = 80, 80
        res = self.upload(workbook)
        self.assertEqual(res.status_code, 400)
        self.assertIn("tidak dapat mengisi", res.data["records"][0])
        params = {"class_group": self.group.id, "term": self.term.id}
        self.assertEqual(self.client.get(reverse("rpt-grades"), params).status_code, 403)
        self.other_teacher.is_active = False  # pengampu nonaktif = kelas dianggap tanpa pengampu
        self.other_teacher.save()
        self.assertEqual(self.upload(workbook).status_code, 200)

    def test_admin_upload_is_final(self):
        self.fill(self.guru, 80)
        self.fill(self.admin, 95)
        self.assertEqual(self.score(self.students[0]).score, 95)
        self.assertFalse(TeacherScore.objects.exists())
