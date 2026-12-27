"""Grafik perkembangan nilai siswa (RPT-L01..L03) & daftar rapor per siswa (RPT-B06)."""

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import Role
from apps.monitoring.models import LeadershipAccess

from .. import services
from ..models import (
    AcademicTerm,
    ClassGroup,
    ClassMember,
    Curriculum,
    ReportArchive,
    ReportGrade,
    ReportState,
    ReportStatus,
    Student,
)
from .helpers import YEAR, RaporFixture, make_user


class TrendTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.waka = make_user("waka", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=self.waka, position="waka_kurikulum")
        self.term1 = AcademicTerm.objects.create(school=self.school, academic_year=YEAR, semester=1)
        mtk1 = self.make_curriculum("MTK", "Matematika", semester=1)
        pai1 = self.make_curriculum("PAI", "Pendidikan Agama", order=1, semester=1)
        mtk2, pai2 = (
            Curriculum.objects.create(school=self.school, program=self.program, semester_number=2,
                                      subject=c.subject, subject_group=self.general, order=c.order, academic_year=YEAR)
            for c in (mtk1, pai1)
        )  # fmt: skip
        self.ani_user = make_user("ani", Role.STUDENT)
        self.ani = self.member("Ani", 1, self.ani_user)
        self.budi = self.member("Budi", 2)
        scores = {
            (self.ani, self.term1): ((mtk1, 70), (pai1, 80)),
            (self.ani, self.term): ((mtk2, 85), (pai2, 78)),
            (self.budi, self.term1): ((mtk1, 90), (pai1, 90)),
            (self.budi, self.term): ((mtk2, 60), (pai2, 60)),
        }
        for (student, term), items in scores.items():
            for curriculum, score in items:
                ReportGrade.objects.create(school=self.school, student=student, curriculum=curriculum, term=term,
                                           class_group=self.group, score=score)  # fmt: skip

    def member(self, name, number, user=None):
        student = Student.objects.create(school=self.school, full_name=name, user=user)
        ClassMember.objects.create(school=self.school, class_group=self.group, student=student, number=number)
        return student

    def trend(self, user, **params):
        self.client.force_authenticate(user)
        return self.client.get(reverse("rpt-student-trend", args=[self.ani.id]), params)

    def test_semesters_subjects_and_rank(self):
        data = self.trend(self.waka).data
        self.assertEqual(data["version"], "resmi")
        self.assertEqual([s["semester_number"] for s in data["semesters"]], [1, 2])
        self.assertEqual([s["average"] for s in data["semesters"]], [75.0, 81.5])
        self.assertEqual([(s["rank"], s["class_size"]) for s in data["semesters"]], [(2, 2), (1, 2)])
        subjects = {s["name"]: s for s in data["subjects"]}
        self.assertEqual(subjects["Matematika"]["scores"], [70, 85])
        self.assertEqual(subjects["Matematika"]["change"], 15)
        self.assertEqual(data["summary"]["improved"], ["Matematika"])
        self.assertEqual(data["summary"]["declined"], ["Pendidikan Agama"])
        self.assertEqual(data["summary"]["change"], 6.5)
        self.assertEqual(data["summary"]["best"], "Pendidikan Agama")

    def test_versions(self):
        ReportGrade.objects.filter(student=self.ani, term=self.term1).update(official_score=80)
        official = self.trend(self.waka).data
        self.assertEqual(official["semesters"][0]["average"], 80.0)
        pure = self.trend(self.waka, versi="murni").data
        self.assertEqual(pure["version"], "murni")
        self.assertEqual(pure["semesters"][0]["average"], 75.0)
        self.assertEqual(self.trend(self.waka, versi="dinas").status_code, 400)

    def test_access(self):
        self.assertEqual(self.trend(self.guru).status_code, 404)
        self.assertEqual(self.trend(self.wali).status_code, 200)  # wali kelas siswa ini
        self.assertEqual(self.trend(self.admin).status_code, 200)
        self.client.force_authenticate(self.guru)
        rows = self.client.get(reverse("rpt-student-list")).data["results"]
        self.assertFalse(any(r["can_view_grades"] for r in rows))
        self.client.force_authenticate(self.wali)
        rows = self.client.get(reverse("rpt-student-list")).data["results"]
        self.assertTrue(all(r["can_view_grades"] for r in rows))

    def test_student_sees_released_official_only(self):
        ReportGrade.objects.filter(student=self.ani, term=self.term).update(official_score=90)
        self.client.force_authenticate(self.ani_user)
        url = reverse("rpt-my-trend")
        self.assertEqual(self.client.get(url).data["semesters"], [])  # belum ada yang dirilis
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                    state=ReportState.FINAL, released_at=timezone.now())  # fmt: skip
        data = self.client.get(url, {"versi": "murni"}).data  # permintaan murni diabaikan
        self.assertEqual(data["version"], "resmi")
        self.assertEqual([s["semester_number"] for s in data["semesters"]], [2])
        self.assertEqual(data["semesters"][0]["average"], 90.0)
        self.client.force_authenticate(self.wali)
        self.assertEqual(self.client.get(url).status_code, 403)

    def reports(self, user):
        self.client.force_authenticate(user)
        return self.client.get(reverse("rpt-student-reports", args=[self.ani.id]))

    def test_report_list(self):
        ReportStatus.objects.create(
            school=self.school, class_group=self.group, term=self.term, state=ReportState.FINAL
        )
        ReportArchive.objects.create(school=self.school, class_group=self.group, term=self.term1)
        rows = self.reports(self.waka).data
        self.assertEqual([r["semester_number"] for r in rows], [2, 1])  # terbaru dulu
        self.assertEqual([r["state"] for r in rows], ["final", "final"])  # arsip = Final
        self.assertEqual([r["archived"] for r in rows], [False, True])
        self.assertTrue(all(r["can_open"] for r in rows))
        ReportGrade.objects.filter(student=self.ani, term=self.term).update(score=None, official_score=None)
        self.assertEqual([r["semester_number"] for r in self.reports(self.waka).data], [1])  # tanpa nilai

    def test_report_list_access_matches_print(self):
        self.assertEqual(self.reports(self.guru).status_code, 404)
        # wali kelas tahun lain melihat daftarnya, tetapi hanya boleh membuka rapor rombelnya sendiri
        other = ClassGroup.objects.create(school=self.school, academic_year="2030/2031", name="Lain", grade="XII",
                                          program=self.program, homeroom_teacher=self.guru)  # fmt: skip
        ClassMember.objects.create(school=self.school, class_group=other, student=self.ani, number=1)
        for user, allowed in ((self.guru, False), (self.wali, True), (self.admin, True)):
            rows = self.reports(user).data
            self.assertEqual([r["can_open"] for r in rows], [allowed, allowed])
            printed = self.client.get(
                reverse("rpt-report-print"), {"class_group": self.group.id, "term": self.term.id}
            )
            self.assertEqual(printed.status_code == 200, allowed)
