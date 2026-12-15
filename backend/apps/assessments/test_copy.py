"""Salin asesmen ke kelas lain (mapel sama): hak akses, isi salinan, gambar, acara ujian, tenggat."""

import shutil
import tempfile
from datetime import date, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school
from apps.exams.models import ExamEvent

from .models import Assessment, Attempt, Question, QuestionImage

TEMP_MEDIA = tempfile.mkdtemp()


def make_user(username, role, **extra):
    user = User.objects.create_user(
        username=username, password="rahasia123", full_name=username, role=role, **extra
    )
    user.schools.add(default_school())
    return user


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class CopyAssessmentTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.school = default_school()
        self.siti = make_user("siti", Role.TEACHER)
        self.budi = make_user("budi", Role.TEACHER)
        self.rudi = make_user("rudi", Role.TEACHER)
        year = "2026/2027"
        self.rpl = Classroom.objects.create(
            school=self.school, name="X RPL 1", grade="X", major="RPL", academic_year=year
        )
        self.tkj = Classroom.objects.create(
            school=self.school, name="X TKJ 1", grade="X", major="TKJ", academic_year=year
        )
        self.xi = Classroom.objects.create(
            school=self.school, name="XI RPL 1", grade="XI", major="RPL", academic_year=year
        )
        bindo = Subject.objects.create(school=self.school, code="BIN", name="Bahasa Indonesia")
        mtk = Subject.objects.create(school=self.school, code="MTK", name="Matematika")
        self.source_ta = TeachingAssignment.objects.create(
            teacher=self.siti, subject=bindo, classroom=self.rpl
        )
        # Kelas TKJ diampu guru lain; tetap boleh jadi tujuan (sama dengan Salin Materi).
        self.tkj_ta = TeachingAssignment.objects.create(teacher=self.budi, subject=bindo, classroom=self.tkj)
        self.xi_ta = TeachingAssignment.objects.create(teacher=self.siti, subject=bindo, classroom=self.xi)
        self.mtk_ta = TeachingAssignment.objects.create(teacher=self.siti, subject=mtk, classroom=self.tkj)
        self.rudi_ta = TeachingAssignment.objects.create(teacher=self.rudi, subject=mtk, classroom=self.rpl)

        self.event = ExamEvent.objects.create(
            school=self.school,
            name="PTS Ganjil",
            academic_year=year,
            grades=["X"],
            exam_start=date(2026, 10, 1),
        )
        self.assessment = Assessment.objects.create(
            teaching_assignment=self.source_ta,
            title="PTS Bahasa Indonesia",
            instructions="Kerjakan dengan jujur.",
            due_at=timezone.now() + timedelta(days=3),
            duration_minutes=60,
            passing_score=75,
            remedial_attempts=1,
            remedial_due_at=timezone.now() + timedelta(days=5),
            max_violations=3,
            exam_event=self.event,
            is_published=True,
            created_by=self.siti,
        )
        self.pg = Question.objects.create(
            assessment=self.assessment,
            order=1,
            text="Ide pokok paragraf?",
            choices=["A", "B", "C"],
            correct_choice=1,
        )
        Question.objects.create(
            assessment=self.assessment, order=2, kind="fill_blank", text="Lengkapi",
            content={"text": "x"}, answer_key={"gaps": ["y"]},
        )  # fmt: skip
        QuestionImage.objects.create(
            question=self.pg, slot="question", file=SimpleUploadedFile("gambar.png", b"isi-gambar"),
            original_filename="gambar.png",
        )  # fmt: skip
        self.client.force_authenticate(self.siti)

    def copy(self, targets, **extra):
        return self.client.post(
            reverse("assessment-copy", args=[self.assessment.id]),
            {"targets": targets, **extra},
            format="json",
        )

    def test_targets_same_subject_other_classes(self):
        res = self.client.get(reverse("assessment-copy-targets", args=[self.assessment.id]))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        by_id = {t["teaching_assignment"]: t for t in res.data}
        self.assertEqual(set(by_id), {self.tkj_ta.id, self.xi_ta.id})
        self.assertTrue(by_id[self.tkj_ta.id]["exam_event"])
        self.assertFalse(by_id[self.xi_ta.id]["exam_event"])

    def test_copy_to_many_classes_as_draft(self):
        Attempt.objects.create(
            assessment=self.assessment, student=make_user("ani", Role.STUDENT, classroom=self.rpl)
        )
        res = self.copy([self.tkj_ta.id, self.xi_ta.id])
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(res.data["copied"], 2)
        tkj = Assessment.objects.get(teaching_assignment=self.tkj_ta)
        xi = Assessment.objects.get(teaching_assignment=self.xi_ta)
        for copy in (tkj, xi):
            self.assertFalse(copy.is_published)
            self.assertEqual(copy.created_by, self.siti)
            self.assertEqual(
                (
                    copy.title,
                    copy.duration_minutes,
                    copy.passing_score,
                    copy.remedial_attempts,
                    copy.max_violations,
                ),
                ("PTS Bahasa Indonesia", 60, 75, 1, 3),
            )
            self.assertEqual(copy.due_at, self.assessment.due_at)
            self.assertEqual(copy.questions.count(), 2)
            self.assertFalse(copy.attempts.exists())
        # Acara ujian hanya ikut ke kelas yang termasuk acara (tingkat X).
        self.assertEqual(tkj.exam_event, self.event)
        self.assertIsNone(xi.exam_event)
        # Kunci soal interaktif & PG ikut; gambar disalin ke file baru.
        question = tkj.questions.get(order=1)
        self.assertEqual(question.correct_choice, 1)
        self.assertEqual(tkj.questions.get(order=2).answer_key, {"gaps": ["y"]})
        image = question.images.get()
        original = self.pg.images.get()
        self.assertNotEqual(image.file.name, original.file.name)
        with image.file.open("rb") as handle:
            self.assertEqual(handle.read(), b"isi-gambar")
        # Menghapus salinan tidak menghapus gambar asal.
        tkj.delete()
        self.assertTrue(original.file.storage.exists(original.file.name))

    def test_new_due_date_shifts_remedial(self):
        new_due = self.assessment.due_at + timedelta(days=7)
        res = self.copy([self.tkj_ta.id], due_at=new_due.isoformat())
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        copy = Assessment.objects.get(teaching_assignment=self.tkj_ta)
        self.assertEqual(copy.due_at, new_due)
        self.assertEqual(copy.remedial_due_at, self.assessment.remedial_due_at + timedelta(days=7))

    def test_past_due_source_needs_new_due(self):
        Assessment.objects.filter(pk=self.assessment.pk).update(
            due_at=timezone.now() - timedelta(days=1), remedial_due_at=None
        )
        res = self.copy([self.tkj_ta.id])
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("due_at", res.data)
        res = self.copy([self.tkj_ta.id], due_at=(timezone.now() - timedelta(hours=1)).isoformat())
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rejects_other_subject_or_same_class(self):
        for target in (self.mtk_ta.id, self.source_ta.id, self.rudi_ta.id):
            res = self.copy([self.tkj_ta.id, target])
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Assessment.objects.count(), 1)

    def test_only_team_teacher_can_copy(self):
        self.client.force_authenticate(self.rudi)
        self.assertEqual(self.copy([self.tkj_ta.id]).status_code, status.HTTP_404_NOT_FOUND)
        admin = make_user("admin", Role.ADMIN)
        self.client.force_authenticate(admin)
        self.assertEqual(self.copy([self.tkj_ta.id]).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(make_user("ani", Role.STUDENT, classroom=self.rpl))
        self.assertEqual(self.copy([self.tkj_ta.id]).status_code, status.HTTP_403_FORBIDDEN)

    def test_copy_follows_panitia_schedule_of_target_class(self):
        """Kelas tujuan sudah dijadwalkan panitia (sesi berbeda): salinan memakai jadwal itu, bukan jam asal."""
        admin = make_user("panitia", Role.ADMIN)
        opens = (timezone.now() + timedelta(days=2)).replace(microsecond=0)
        shell = Assessment.objects.create(
            teaching_assignment=self.tkj_ta, title="pts  bahasa indonesia", opens_at=opens,
            due_at=opens + timedelta(minutes=75), duration_minutes=75, scheduled_by=admin,
        )  # fmt: skip
        res = self.copy([self.tkj_ta.id, self.xi_ta.id])
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertIn("X TKJ 1 mengikuti Jadwal Ujian panitia", res.data["detail"])
        tkj = Assessment.objects.filter(teaching_assignment=self.tkj_ta).exclude(pk=shell.pk).get()
        self.assertEqual((tkj.opens_at, tkj.due_at, tkj.duration_minutes), (shell.opens_at, shell.due_at, 75))
        self.assertEqual(tkj.scheduled_by, admin)
        self.assertFalse(tkj.is_published)
        # Tenggat remedial asal (5 hari) masih sesudah tenggat panitia, jadi tetap.
        self.assertEqual(tkj.remedial_due_at, self.assessment.remedial_due_at)
        # Kelas tanpa jadwal panitia tetap mengikuti jadwal asal.
        xi = Assessment.objects.get(teaching_assignment=self.xi_ta)
        self.assertEqual(
            (xi.due_at, xi.duration_minutes, xi.scheduled_by), (self.assessment.due_at, 60, None)
        )
