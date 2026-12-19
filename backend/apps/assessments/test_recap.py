"""Rekap nilai asesmen: per kelas (admin & wali kelas) dan satu asesmen lintas kelas (admin)."""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school

from .models import Assessment, Attempt, Question
from .recap import remedial_text


def make_user(username, role, **extra):
    user = User.objects.create_user(
        username=username, password="rahasia123", full_name=username.title(), role=role, **extra
    )
    user.schools.add(default_school())
    return user


class AssessmentRecapTests(APITestCase):
    def setUp(self):
        school = default_school()
        self.admin = make_user("admin", Role.ADMIN)
        self.siti = make_user("siti", Role.TEACHER)
        self.wali = make_user("wali", Role.TEACHER)
        year = "2026/2027"
        self.rpl = Classroom.objects.create(
            school=school,
            name="X RPL 1",
            grade="X",
            major="RPL",
            academic_year=year,
            homeroom_teacher=self.wali,
        )
        self.tkj = Classroom.objects.create(
            school=school, name="X TKJ 1", grade="X", major="TKJ", academic_year=year
        )
        bindo = Subject.objects.create(school=school, code="BIN", name="Bahasa Indonesia")
        mtk = Subject.objects.create(school=school, code="MTK", name="Matematika")
        rpl_bin = TeachingAssignment.objects.create(teacher=self.siti, subject=bindo, classroom=self.rpl)
        rpl_mtk = TeachingAssignment.objects.create(teacher=self.siti, subject=mtk, classroom=self.rpl)
        tkj_bin = TeachingAssignment.objects.create(teacher=self.siti, subject=bindo, classroom=self.tkj)
        self.ani = make_user("ani", Role.STUDENT, classroom=self.rpl)
        self.budi = make_user("budi", Role.STUDENT, classroom=self.rpl)
        self.citra = make_user("citra", Role.STUDENT, classroom=self.tkj)

        self.pts_rpl = self.assessment(rpl_bin, "PTS Bahasa Indonesia")
        self.pts_tkj = self.assessment(tkj_bin, "pts  bahasa indonesia")  # judul sama (beda huruf/spasi)
        self.kuis_mtk = self.assessment(rpl_mtk, "Kuis Pecahan", passing_score=None)
        self.assessment(rpl_bin, "Draf", is_published=False)
        # Ani tuntas (8/10 = 80), Budi di bawah KKM (5/10), Citra 9/10, Ani 60 di kuis tanpa KKM.
        self.attempt(self.pts_rpl, self.ani, 8)
        self.attempt(self.pts_rpl, self.budi, 5)
        self.attempt(self.pts_tkj, self.citra, 9)
        self.attempt(self.kuis_mtk, self.ani, 6)

    def assessment(self, assignment, title, passing_score=75, is_published=True):
        a = Assessment.objects.create(
            teaching_assignment=assignment, title=title, due_at=timezone.now() - timedelta(days=1),
            passing_score=passing_score, is_published=is_published,
        )  # fmt: skip
        Question.objects.create(assessment=a, text="Soal", choices=["A", "B"], correct_choice=0, points=10)
        return a

    def attempt(self, assessment, student, score):
        return Attempt.objects.create(
            assessment=assessment, student=student, submitted_at=timezone.now(), score=score
        )

    def test_classroom_recap(self):
        self.client.force_authenticate(self.admin)
        res = self.client.get(reverse("classroom-assessment-recap", args=[self.rpl.id]))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        titles = [a["title"] for s in res.data["subjects"] for a in s["assessments"]]
        self.assertEqual(titles, ["PTS Bahasa Indonesia", "Kuis Pecahan"])  # draf tidak ikut
        rows = {r["student"]["full_name"]: r for r in res.data["rows"]}
        ani, budi = rows["Ani"], rows["Budi"]
        self.assertEqual(ani["results"][self.pts_rpl.id]["status"], "passed")
        self.assertEqual(ani["results"][self.pts_rpl.id]["score"], 80.0)
        self.assertEqual(budi["results"][self.pts_rpl.id]["status"], "failed")
        self.assertEqual(budi["results"][self.kuis_mtk.id]["status"], "none")
        self.assertEqual(ani["overall"], 70.0)  # (80 + 60) / 2
        self.assertEqual(budi["overall"], 50.0)  # kuis yang belum dikerjakan tidak dihitung
        summary = res.data["summary"][self.pts_rpl.id]
        self.assertEqual((summary["passed"], summary["failed"], summary["average"]), (1, 1, 65.0))

        res = self.client.get(reverse("classroom-assessment-recap-export", args=[self.rpl.id]))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("spreadsheetml", res["Content-Type"])

    def test_remedial_score_kept(self):
        """Lulus remedial: nilai akhir = KKM, nilai asli remedial tetap tampil (sel "75 (R: 90)")."""
        Assessment.objects.filter(pk=self.pts_rpl.pk).update(remedial_attempts=1)
        Attempt.objects.create(
            assessment=self.pts_rpl, student=self.budi, number=2, submitted_at=timezone.now(), score=9
        )
        self.client.force_authenticate(self.admin)
        res = self.client.get(reverse("classroom-assessment-recap", args=[self.rpl.id]))
        cells = {r["student"]["full_name"]: r["results"][self.pts_rpl.id] for r in res.data["rows"]}
        budi = cells["Budi"]
        self.assertEqual((budi["status"], budi["score"], budi["remedial_score"]), ("passed", 75.0, 90.0))
        self.assertIsNone(cells["Ani"]["remedial_score"])
        self.assertEqual(remedial_text(budi), "75 (R: 90)")
        self.assertEqual(remedial_text(cells["Ani"]), 80.0)

    def test_homeroom_teacher_only_own_class(self):
        self.client.force_authenticate(self.wali)
        self.assertEqual(
            self.client.get(reverse("classroom-assessment-recap", args=[self.rpl.id])).status_code, 200
        )
        self.assertEqual(
            self.client.get(reverse("classroom-assessment-recap", args=[self.tkj.id])).status_code, 404
        )
        self.client.force_authenticate(self.ani)
        self.assertEqual(
            self.client.get(reverse("classroom-assessment-recap", args=[self.rpl.id])).status_code, 403
        )

    def test_group_recap_across_classes(self):
        self.client.force_authenticate(self.admin)
        groups = self.client.get(reverse("assessment-groups")).data
        pts = next(g for g in groups if g["subject_name"] == "Bahasa Indonesia")
        self.assertEqual(pts["classrooms"], ["X RPL 1", "X TKJ 1"])
        self.assertEqual(len(groups), 2)  # PTS (2 kelas) + Kuis Pecahan

        res = self.client.get(reverse("assessment-group-recap", args=[pts["assessment"]]))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        by_class = {c["classroom"]["name"]: c["summary"] for c in res.data["classrooms"]}
        self.assertEqual(by_class["X RPL 1"]["average"], 65.0)
        self.assertEqual(by_class["X TKJ 1"]["average"], 90.0)
        self.assertEqual(res.data["summary"]["students"], 3)
        self.assertEqual(res.data["summary"]["passed"], 2)

        res = self.client.get(reverse("assessment-group-recap-export", args=[pts["assessment"]]))
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_group_recap_admin_only(self):
        for user in (self.wali, self.siti, self.ani):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(reverse("assessment-groups")).status_code, 403)
            self.assertEqual(
                self.client.get(reverse("assessment-group-recap", args=[self.pts_rpl.id])).status_code, 403
            )
