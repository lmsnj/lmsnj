from datetime import date

from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import Role
from apps.monitoring.models import LeadershipAccess

from .. import services
from ..models import (
    AcademicTerm,
    AuditLog,
    ClassMember,
    DescriptionBank,
    Predicate,
    PrintTemplate,
    ReportGrade,
    ReportStatus,
    SemesterRecord,
    Signatory,
    Student,
)
from .helpers import RaporFixture, make_user


class ReportStatusTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.waka = make_user("waka", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=self.waka, position="waka_kurikulum")
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama")
        self.ani = Student.objects.create(
            school=self.school, full_name="Ani", nis="1/025.1", nisn="0000000001"
        )
        self.budi = Student.objects.create(school=self.school, full_name="Budi", nis="2", nisn="0000000002")
        for number, student in enumerate([self.ani, self.budi], 1):
            ClassMember.objects.create(
                school=self.school, class_group=self.group, student=student, number=number
            )
        for predicate in Predicate.objects.filter(school=self.school):
            for curriculum in (self.pai, None):
                DescriptionBank.objects.create(
                    school=self.school, program=self.program, semester_number=2, curriculum=curriculum, academic_year=self.term.academic_year,
                    predicate=predicate, text=f"Deskripsi {predicate.name}",
                )  # fmt: skip

    def url(self):
        return reverse("rpt-report-status")

    def status(self, user):
        self.client.force_authenticate(user)
        res = self.client.get(self.url(), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200, res.data)
        return res.data

    def act(self, user, action, **data):
        self.client.force_authenticate(user)
        return self.client.post(
            self.url(), {"class_group": self.group.pk, "action": action, **data}, format="json"
        )

    def grade(self, student, score):
        ReportGrade.objects.create(
            school=self.school, student=student, curriculum=self.pai, term=self.term, class_group=self.group,
            score=score, lms_score=score,
        )  # fmt: skip

    def complete(self):
        """Lengkapi semua yang memblokir: nilai, tanggal rapor, Kepala Sekolah."""
        self.grade(self.ani, 90)
        self.grade(self.budi, 45)  # peringatan: di bawah 50
        self.term.report_date = date(2026, 6, 20)
        self.term.save()
        Signatory.objects.create(
            school=self.school, position="Kepala Sekolah", name="Kepsek", starts_on=date(2025, 1, 1)
        )

    def test_blockers_listed_with_links(self):
        data = self.status(self.wali)
        codes = {i["code"]: i for i in data["issues"]}
        self.assertEqual(data["summary"]["result"], "blocked")
        self.assertIn(f"missing_grade:{self.pai.pk}", codes)
        self.assertEqual(codes[f"missing_grade:{self.pai.pk}"]["link"], {"tab": "nilai"})
        self.assertIn("no_report_date", codes)
        self.assertIn("missing_co_curricular", codes)
        self.assertFalse(data["can"]["submit"])
        self.assertEqual(self.act(self.wali, "submit").status_code, 400)

    def test_report_date_follows_previous_year(self):
        self.complete()
        AcademicTerm.objects.filter(pk=self.term.pk).update(report_date=None)  # 2025/2026 Genap
        last = AcademicTerm.objects.create(
            school=self.school, academic_year="2023/2024", semester=2, report_date=date(2024, 6, 24)
        )
        AcademicTerm.objects.create(  # semester lain tidak dipakai
            school=self.school, academic_year="2024/2025", semester=1, report_date=date(2024, 12, 21)
        )
        codes = {i["code"]: i for i in self.status(self.wali)["issues"]}
        self.assertNotIn("no_report_date", codes)
        self.assertEqual(codes["auto_report_date:2026-06-24"]["level"], "warning")
        self.assertIn("24 Juni 2026", codes["auto_report_date:2026-06-24"]["message"])
        self.client.force_authenticate(self.admin)
        row = self.client.get(f"/api/rapor/terms/{self.term.pk}/").data
        self.assertEqual((row["report_date"], str(row["effective_report_date"])), (None, "2026-06-24"))
        # tahun kabisat, lalu isian admin selalu didahulukan
        AcademicTerm.objects.filter(pk=last.pk).update(report_date=date(2024, 2, 29))
        self.term.refresh_from_db()
        self.assertEqual(services.term_report_date(self.term), date(2026, 2, 28))
        self.term.report_date = date(2026, 7, 1)
        self.term.save()
        self.assertEqual(services.term_report_date(self.term), date(2026, 7, 1))
        self.assertFalse([i for i in self.status(self.wali)["issues"] if "report_date" in i["code"]])

    def test_duplicate_student_numbers_block(self):
        self.complete()
        # nomor induk yang sama persis sudah ditolak database; beda spasi tetap dianggap kembar
        Student.objects.create(school=self.school, full_name="Kembar", nis="1/025.1 ", nisn="0000000003")
        codes = {i["code"] for i in self.status(self.wali)["issues"]}
        self.assertIn(f"duplicate_nis:{self.ani.pk}", codes)

    def test_headmaster_position_from_template(self):
        self.complete()
        PrintTemplate.objects.create(school=self.school, document_type="rapor_semester",
                                     options={"headmaster_position": "Kepala Madrasah"})  # fmt: skip
        codes = {i["code"] for i in self.status(self.wali)["issues"]}
        self.assertIn("no_headmaster", codes)

    def test_full_flow(self):
        self.complete()
        data = self.status(self.wali)
        self.assertEqual(data["summary"], {"result": "warning", "blockers": 0, "warnings": 3})
        self.assertTrue(data["can"]["submit"])
        self.assertEqual(self.act(self.other_teacher, "submit").status_code, 403)
        res = self.act(self.wali, "submit")
        self.assertEqual((res.status_code, res.data["state"]), (200, "submitted"))
        # setelah diajukan wali kelas tidak bisa mengubah data
        self.client.force_authenticate(self.wali)
        res = self.client.put(reverse("rpt-homeroom"), {"class_group": self.group.pk,
                              "records": [{"student": self.ani.pk, "sick": 1}]}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 400)
        # kembalikan wajib catatan
        self.assertEqual(self.act(self.waka, "return").status_code, 400)
        res = self.act(self.waka, "return", note="Lengkapi catatan wali kelas.")
        self.assertEqual(
            (res.data["state"], res.data["return_note"]), ("draft", "Lengkapi catatan wali kelas.")
        )
        self.act(self.wali, "submit")
        # validasi: semua peringatan harus dikonfirmasi
        warnings = [i["code"] for i in self.status(self.waka)["issues"] if i["level"] == "warning"]
        self.assertEqual(self.act(self.wali, "validate", confirmed=warnings).status_code, 403)
        self.assertEqual(self.act(self.waka, "validate", confirmed=warnings[:1]).status_code, 400)
        res = self.act(self.waka, "validate", confirmed=warnings)
        self.assertEqual((res.status_code, res.data["state"]), (200, "final"))
        self.assertEqual(ReportStatus.objects.get().confirmed_warnings, warnings)
        # final: nilai terkunci; Waka tidak bisa membuka, admin bisa dengan alasan
        self.client.force_authenticate(self.admin)
        res = self.client.put(reverse("rpt-grades"), {"class_group": self.group.pk, "records": [
            {"student": self.ani.pk, "curriculum": self.pai.pk, "score": 50}]}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.act(self.waka, "unlock", note="x").status_code, 403)
        self.assertEqual(self.act(self.admin, "unlock").status_code, 400)
        res = self.act(self.admin, "unlock", note="Salah nilai PAI.")
        self.assertEqual(res.data["state"], "draft")
        actions = list(AuditLog.objects.order_by("id").values_list("action", flat=True))
        self.assertEqual(actions, ["submit", "return", "submit", "validate", "confirm_warnings", "unlock"])
        self.assertEqual([h["action_label"] for h in res.data["history"]][0], "Kunci dibuka admin")

    def test_list_and_access(self):
        self.client.force_authenticate(self.waka)
        res = self.client.get(reverse("rpt-report-status-all"))
        self.assertEqual([(g["name"], g["state"], g["result"]) for g in res.data["class_groups"]],
                         [("X-RPL", "draft", "blocked")])  # fmt: skip
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(self.client.get(self.url(), {"class_group": self.group.pk}).status_code, 403)
        self.assertEqual(self.client.get(reverse("rpt-report-status-all")).data["class_groups"], [])
        SemesterRecord.objects.count()  # tabel ada & bisa dibaca
