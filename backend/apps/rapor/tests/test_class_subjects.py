"""Mapel yang tidak diikuti satu rombel (RPT-A11)."""

from django.urls import reverse
from rest_framework.test import APITestCase

from apps.monitoring.models import LeadershipAccess

from .. import class_subjects, grades, graduation, leger, trend, validation
from ..models import (
    AcademicTerm,
    AuditLog,
    ClassGroup,
    ClassMember,
    ClassSubjectExclusion,
    ReportGrade,
    ReportStatus,
)
from .helpers import YEAR
from .test_leger import LegerFixture


class ClassSubjectTests(LegerFixture, APITestCase):
    def setUp(self):
        super().setUp()
        self.math = self.make_curriculum("MTK", "Matematika", order=1)
        self.digital = self.make_curriculum("BWJ", "Digital Marketing", order=2)
        self.parallel = ClassGroup.objects.create(
            school=self.school, academic_year=YEAR, name="X-RPL 2", grade="X", program=self.program
        )
        self.student = self.students(["Budi"])[0]
        self.url = reverse("rpt-class-group-subjects", args=[self.group.pk])

    def put(self, excluded, user=None, **extra):
        self.client.force_authenticate(user or self.admin)
        return self.client.put(self.url, {"term": self.term.pk, "excluded": excluded, **extra}, format="json")

    def names(self, group, term=None):
        return [c.subject.name for c in grades.curricula_for(group, term or self.term)]

    def test_removed_only_from_this_class_and_can_return(self):
        res = self.put([self.digital.subject_id])
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([s["excluded"] for s in res.data["subjects"]], [False, True])
        self.assertEqual(self.names(self.group), ["Matematika"])
        self.assertEqual(self.names(self.parallel), ["Matematika", "Digital Marketing"])
        codes = [i["code"] for g in leger.build(self.group, self.term)["groups"] for i in g["curricula"]]
        self.assertEqual(codes, ["MTK"])
        self.assertNotIn("Digital Marketing", str(validation.check(self.group, self.term)))
        self.assertIn("Digital Marketing", AuditLog.objects.get(action="mapel_rombel").note)
        self.assertEqual(self.put([]).status_code, 200)
        self.assertEqual(self.names(self.group), ["Matematika", "Digital Marketing"])

    def test_scores_need_confirmation_and_are_kept(self):
        self.grade(self.student, self.math, 80)
        self.grade(self.student, self.digital, 60)
        res = self.put([self.digital.subject_id])
        self.assertEqual(res.status_code, 400)
        self.assertIn("1 siswa", str(res.data))
        self.assertEqual(self.put([self.digital.subject_id], confirm=True).status_code, 200)
        self.assertEqual(ReportGrade.objects.count(), 2)
        self.assertEqual(leger.build(self.group, self.term)["students"][0]["average"], 80)
        self.assertEqual([s["name"] for s in trend.build(self.student, "murni")["subjects"]], ["Matematika"])
        scores, rows = graduation.score_rows([self.student.pk], 6, "murni")
        self.assertEqual(list(scores[self.student.pk]), [self.math.subject_id])
        self.assertEqual([s["name"] for s in graduation.subjects_for(self.group, rows)], ["Matematika"])
        self.put([])
        self.assertEqual(leger.build(self.group, self.term)["students"][0]["average"], 70)

    def test_other_semester_follows_unless_locked_or_graded(self):
        other = AcademicTerm.objects.create(school=self.school, academic_year=YEAR, semester=1)
        self.put([self.digital.subject_id])
        self.assertEqual(set(ClassSubjectExclusion.objects.values_list("semester", flat=True)), {1, 2})
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=other, state="final")
        self.put([])
        self.assertEqual(list(ClassSubjectExclusion.objects.values_list("semester", flat=True)), [1])

    def test_locked_report_and_bad_input_refused(self):
        self.assertEqual(self.put([999999]).status_code, 400)
        self.assertEqual(self.put([self.math.subject_id, self.digital.subject_id]).status_code, 400)
        ReportStatus.objects.create(
            school=self.school, class_group=self.group, term=self.term, state="submitted"
        )
        self.assertEqual(self.put([self.digital.subject_id]).status_code, 400)
        self.assertFalse(ClassSubjectExclusion.objects.exists())

    def test_access(self):
        self.assertEqual(self.put([self.digital.subject_id], user=self.wali).status_code, 403)
        self.assertEqual(self.client.get(self.url, {"term": self.term.pk}).status_code, 200)
        self.client.force_authenticate(self.guru)
        self.assertEqual(self.client.get(self.url, {"term": self.term.pk}).status_code, 404)
        LeadershipAccess.objects.create(school=self.school, user=self.guru, position="waka_kurikulum")
        self.assertEqual(self.put([self.digital.subject_id], user=self.guru).status_code, 200)
