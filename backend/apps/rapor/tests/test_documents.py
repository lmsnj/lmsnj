"""Dokumen terbit, kode verifikasi, dan halaman verifikasi publik (Tahap 4 langkah 4b: RPT-G04, H10..H12)."""

from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import Role
from apps.monitoring.models import LeadershipAccess

from .. import documents, services
from ..models import ClassMember, DocumentIssue, ReportGrade, ReportState, ReportStatus, Student
from .helpers import RaporFixture, make_user


class DocumentTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.waka = make_user("waka", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=self.waka, position="waka_kurikulum")
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama")
        self.ani = Student.objects.create(school=self.school, full_name="Ani", nisn="0100000132",
                                          address="Jl. Rahasia 1")  # fmt: skip
        ClassMember.objects.create(school=self.school, class_group=self.group, student=self.ani, number=1)
        self.grade = ReportGrade.objects.create(school=self.school, student=self.ani, curriculum=self.pai,
                                                term=self.term, class_group=self.group, score=88)  # fmt: skip
        self.client.force_authenticate(self.admin)

    def finalize(self):
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                    state=ReportState.FINAL)  # fmt: skip

    def print_code(self):
        res = self.client.get(reverse("rpt-report-print"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200, res.data)
        return res.data["students"][0].get("verification", {}).get("code")

    def verify(self, code):
        self.client.force_authenticate(None)
        res = self.client.get(reverse("rpt-verify", args=[code]))
        self.client.force_authenticate(self.admin)
        return res

    def test_draft_report_has_no_code(self):
        self.assertIsNone(self.print_code())
        self.assertFalse(DocumentIssue.objects.exists())

    def test_final_report_code_stable_until_content_changes(self):
        self.finalize()
        first = self.print_code()
        self.assertRegex(first, r"^[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$")
        self.assertEqual(self.print_code(), first)  # cetak ulang = kode sama
        self.assertEqual(DocumentIssue.objects.count(), 1)
        self.grade.score = 90
        self.grade.save()
        second = self.print_code()
        self.assertNotEqual(second, first)
        old = DocumentIssue.objects.get(code=documents.normalize_code(first))
        self.assertEqual((old.is_valid, old.revoked_reason), (False, documents.REISSUED))
        self.assertEqual(old.replaced_by.code, documents.normalize_code(second))

    def test_public_verify_shows_identity_without_scores(self):
        self.finalize()
        code = self.print_code()
        res = self.verify(code.lower().replace("-", " "))  # huruf kecil & spasi tetap dikenali
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["valid"], res.data["kind_label"], res.data["student_name"], res.data["nisn"]),
                         (True, "Rapor Semester", "Ani", "01******32"))  # fmt: skip
        self.assertEqual((res.data["class_name"], res.data["period"]), ("X-RPL", "2025/2026 Genap"))
        # waktu terbit dikecualikan: mikrodetiknya bisa kebetulan memuat "88"
        text = str({k: v for k, v in res.data.items() if k != "issued_at"})
        self.assertNotIn("88", text.replace(res.data["code"], ""))
        self.assertNotIn("Rahasia", text)
        self.assertEqual(self.verify("AAAA-BBBB-CCCC").status_code, 404)

    def test_identity_is_snapshot(self):
        self.finalize()
        code = self.print_code()
        self.ani.full_name = "Ani Berubah"
        self.ani.save()
        self.assertEqual(self.verify(code).data["student_name"], "Ani")

    def test_revoke_and_reissue(self):
        self.finalize()
        code = self.print_code()
        document = DocumentIssue.objects.get()
        url = reverse("rpt-document-revoke", args=[document.pk])
        self.client.force_authenticate(self.guru)
        self.assertEqual(self.client.post(url, {"reason": "x"}, format="json").status_code, 403)
        self.client.force_authenticate(self.waka)
        self.assertEqual(self.client.post(url, {"reason": " "}, format="json").status_code, 400)
        res = self.client.post(url, {"reason": "Salah cetak nama"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertFalse(res.data["valid"])
        data = self.verify(code).data
        self.assertEqual(
            (data["valid"], data["revoked_reason"], data["replaced"]), (False, "Salah cetak nama", False)
        )
        self.client.force_authenticate(self.admin)
        self.assertNotEqual(self.print_code(), code)  # cetak berikutnya = kode baru

    def test_document_list_access_and_filters(self):
        self.finalize()
        self.print_code()
        res = self.client.get(reverse("rpt-documents"), {"valid": "1", "q": "ani"})
        self.assertEqual(res.status_code, 200)
        rows = res.data["results"] if isinstance(res.data, dict) else res.data
        self.assertEqual([(r["kind"], r["student_name"], r["issued_by_name"]) for r in rows],
                         [("rapor", "Ani", self.admin.full_name)])  # fmt: skip
        self.client.force_authenticate(self.guru)
        self.assertEqual(self.client.get(reverse("rpt-documents")).status_code, 403)
