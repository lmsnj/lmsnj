"""Audit perubahan nilai setelah rapor diajukan (Tahap 4 langkah 4a: RPT-G05)."""

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from .. import grades
from ..models import ClassMember, GradeHistory, ReportGrade, ReportStatus, Student
from .helpers import RaporFixture


class GradeAuditTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        self.mtk = self.make_curriculum("MTK", "Matematika")
        self.ani = Student.objects.create(school=self.school, full_name="Ani")
        ClassMember.objects.create(school=self.school, class_group=self.group, student=self.ani, number=1)
        self.curricula = {self.mtk.id: self.mtk}

    def save(self, **record):
        grades.save_records(self.group, self.term, self.curricula,
                            [{"student": self.ani.pk, "curriculum": self.mtk.pk, **record}], self.admin)  # fmt: skip

    def submitted_then_returned(self):
        # status Draf lagi (dikembalikan) tetapi pernah diajukan
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                    submitted_by=self.wali, submitted_at=timezone.now())  # fmt: skip

    def history(self):
        return [(h.old_score, h.new_score, h.reason, h.changed_by_id)
                for h in GradeHistory.objects.order_by("id")]  # fmt: skip

    def test_changes_before_submission_not_logged(self):
        self.save(score=70)
        self.save(score=75)
        self.assertEqual(self.history(), [])

    def test_changes_after_submission_logged_with_reason(self):
        self.save(score=70)
        ReportGrade.objects.update(lms_score=80, is_overridden=True)
        self.submitted_then_returned()
        self.save(score=72)
        self.save(score=72)  # tidak berubah = tidak dicatat
        self.save(reset=True)
        self.save(description="Deskripsi baru")  # hanya deskripsi = bukan perubahan nilai
        self.save(score=90, source="import")
        self.assertEqual(self.history(), [(70, 72, "manual", self.admin.id), (72, 80, "reset", self.admin.id),
                                          (80, 90, "import", self.admin.id)])  # fmt: skip

    def test_status_payload_lists_changes(self):
        self.save(score=70)
        self.submitted_then_returned()
        self.save(score=85)
        self.client.force_authenticate(self.admin)
        res = self.client.get(reverse("rpt-report-status"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200, res.data)
        changes = res.data["grade_changes"]
        self.assertEqual(changes["total"], 1)
        row = changes["rows"][0]
        self.assertEqual((row["student"], row["subject"], row["old_score"], row["new_score"], row["reason_label"],
                          row["user"]), ("Ani", "Matematika", 70, 85, "Diubah manual", self.admin.full_name))  # fmt: skip
