"""Rekap panitia ujian: pengumpulan soal guru & peserta ujian (exam_recap.py)."""

from datetime import timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school
from apps.school_settings.models import SchoolSetting, Scope

from .models import Assessment, Attempt, Question

COLLECTION = "/api/assessments/question-collection/"
PARTICIPATION = "/api/assessments/participation/"


def make_user(username, role, **extra):
    user = User.objects.create_user(
        username=username, password="rahasia123", full_name=username.title(), role=role, **extra
    )
    user.schools.add(default_school())
    return user


class ExamRecapTests(APITestCase):
    def setUp(self):
        school = default_school()
        self.admin = make_user("admin", Role.ADMIN)
        self.siti = make_user("siti", Role.TEACHER)
        self.budi_guru = make_user("budiguru", Role.TEACHER)
        self.rina = make_user("rina", Role.TEACHER)
        self.rpl = Classroom.objects.create(
            school=school, name="X RPL 1", grade="X", major="RPL", academic_year="2026/2027"
        )
        old = Classroom.objects.create(
            school=school, name="X RPL 1", grade="X", major="RPL", academic_year="2025/2026"
        )
        mtk = Subject.objects.create(school=school, code="MTK", name="Matematika")
        bin_ = Subject.objects.create(school=school, code="BIN", name="Bahasa Indonesia")
        ipa = Subject.objects.create(school=school, code="IPA", name="IPA")
        pai = Subject.objects.create(school=school, code="PAI", name="PAI")
        self.mtk = TeachingAssignment.objects.create(teacher=self.siti, subject=mtk, classroom=self.rpl)
        # Tim: Rina & Siti sama-sama mengajar B. Indonesia; asesmen dibuat Siti.
        self.bin = TeachingAssignment.objects.create(teacher=self.siti, subject=bin_, classroom=self.rpl)
        TeachingAssignment.objects.create(teacher=self.rina, subject=bin_, classroom=self.rpl)
        self.ipa = TeachingAssignment.objects.create(teacher=self.budi_guru, subject=ipa, classroom=self.rpl)
        TeachingAssignment.objects.create(teacher=self.budi_guru, subject=pai, classroom=self.rpl)
        TeachingAssignment.objects.create(teacher=self.budi_guru, subject=pai, classroom=old)

        self.sas_mtk = self.assessment(self.mtk, "SAS Matematika", keys=True)
        self.sas_bin = self.assessment(self.bin, "SAS B. Indonesia", keys=False)  # soal tanpa kunci
        self.sas_ipa = self.assessment(self.ipa, "SAS IPA", questions=False, published=False)
        self.assessment(self.mtk, "Kuis Bab 1", keys=True)

        self.ani = make_user("ani", Role.STUDENT, classroom=self.rpl)
        self.bayu = make_user("bayu", Role.STUDENT, classroom=self.rpl)
        self.cici = make_user("cici", Role.STUDENT, classroom=self.rpl)
        make_user("lulus", Role.STUDENT, classroom=self.rpl, is_active=False)

    def assessment(self, ta, title, keys=True, questions=True, published=True):
        a = Assessment.objects.create(
            teaching_assignment=ta,
            title=title,
            due_at=timezone.now() + timedelta(days=1),
            is_published=published,
        )
        if questions:
            Question.objects.create(
                assessment=a, text="Soal", choices=["A", "B"], correct_choice=0 if keys else None
            )
        return a

    def test_question_collection(self):
        self.client.force_authenticate(self.admin)
        res = self.client.get(COLLECTION, {"q": "sas"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["academic_year"], "2026/2027")  # kelas tahun lalu tidak ikut
        rows = {(r["teacher"]["full_name"], r["subject"]["name"]): r for r in res.data["rows"]}
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[("Siti", "Matematika")]["status"], "ready")
        self.assertEqual(
            [a["title"] for a in rows[("Siti", "Matematika")]["assessments"]], ["SAS Matematika"]
        )
        self.assertEqual(rows[("Siti", "Bahasa Indonesia")]["status"], "no_key")
        self.assertEqual(rows[("Rina", "Bahasa Indonesia")]["status"], "no_key")  # asesmen tim
        self.assertEqual(rows[("Budiguru", "IPA")]["status"], "empty")
        self.assertEqual(rows[("Budiguru", "PAI")]["status"], "missing")

        res = self.client.get(COLLECTION, {"year": "2025/2026"})
        self.assertEqual([r["subject"]["name"] for r in res.data["rows"]], ["PAI"])

    def test_subject_not_examined_is_left_out(self):
        """Pengaturan ujian.diujikan dimatikan untuk satu mapel (mis. BK): mapel itu hilang dari kedua rekap."""
        SchoolSetting.objects.create(
            school=default_school(), scope=Scope.SUBJECT, scope_id=self.mtk.subject_id, key="ujian.diujikan",
            value=False,
        )  # fmt: skip
        self.client.force_authenticate(self.admin)
        subjects = {r["subject"]["name"] for r in self.client.get(COLLECTION, {"q": "sas"}).data["rows"]}
        self.assertNotIn("Matematika", subjects)
        self.assertIn("Bahasa Indonesia", subjects)
        titles = {r["title"] for r in self.client.get(PARTICIPATION, {"q": "SAS"}).data["rows"]}
        self.assertEqual(titles, {"SAS B. Indonesia"})

    def test_participation(self):
        Attempt.objects.create(assessment=self.sas_mtk, student=self.ani, submitted_at=timezone.now())
        Attempt.objects.create(assessment=self.sas_mtk, student=self.bayu)  # sedang mengerjakan
        self.client.force_authenticate(self.admin)
        res = self.client.get(PARTICIPATION, {"q": "SAS"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        rows = {r["title"]: r for r in res.data["rows"]}
        self.assertEqual(set(rows), {"SAS Matematika", "SAS B. Indonesia"})  # draf tidak ikut
        mtk = rows["SAS Matematika"]
        self.assertEqual(mtk["student_count"], 3)  # siswa nonaktif tidak dihitung
        self.assertEqual(mtk["submitted"], 1)
        self.assertEqual([s["full_name"] for s in mtk["in_progress"]], ["Bayu"])
        self.assertEqual([s["full_name"] for s in mtk["absent"]], ["Cici"])
        self.assertEqual(len(rows["SAS B. Indonesia"]["absent"]), 3)

    def test_admin_only(self):
        for user in (self.siti, self.ani):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(COLLECTION).status_code, status.HTTP_403_FORBIDDEN)
            self.assertEqual(self.client.get(PARTICIPATION).status_code, status.HTTP_403_FORBIDDEN)

    def test_remedial_list(self):
        """Daftar Siswa Remedial: hanya siswa di bawah KKM yang masih punya kesempatan, satu baris per siswa."""
        opens = timezone.now() + timedelta(days=5)
        Assessment.objects.filter(pk__in=[self.sas_mtk.pk, self.sas_bin.pk]).update(
            passing_score=75, remedial_attempts=1, remedial_opens_at=opens,
            remedial_due_at=opens + timedelta(hours=6),
        )  # fmt: skip
        now = timezone.now()
        Attempt.objects.create(
            assessment=self.sas_mtk, student=self.ani, submitted_at=now, score=0
        )  # remedial
        Attempt.objects.create(
            assessment=self.sas_mtk, student=self.bayu, submitted_at=now, score=1
        )  # tuntas
        Attempt.objects.create(assessment=self.sas_mtk, student=self.cici)  # belum dikumpulkan
        self.sas_bin.questions.update(correct_choice=0)
        Attempt.objects.create(
            assessment=self.sas_bin, student=self.ani, submitted_at=now, score=0
        )  # remedial
        # Sudah remedial dan masih gagal (kesempatan habis) -> tidak tercantum.
        Attempt.objects.create(assessment=self.sas_bin, student=self.bayu, submitted_at=now, score=0)
        Attempt.objects.create(
            assessment=self.sas_bin, student=self.bayu, number=2, submitted_at=now, score=0
        )

        self.client.force_authenticate(self.admin)
        res = self.client.get("/api/assessments/remedial-list/", {"q": "SAS"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        rows = res.data["rows"]
        self.assertEqual([r["student"]["full_name"] for r in rows], ["Ani"])
        self.assertEqual([i["subject"] for i in rows[0]["items"]], ["Bahasa Indonesia", "Matematika"])
        self.assertEqual(rows[0]["items"][0]["score"], 0.0)
        self.assertEqual(res.data["schedule"]["opens_at"], opens)

        self.client.force_authenticate(self.siti)
        self.assertEqual(
            self.client.get("/api/assessments/remedial-list/").status_code, status.HTTP_403_FORBIDDEN
        )
