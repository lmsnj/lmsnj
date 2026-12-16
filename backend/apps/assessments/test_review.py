"""Rincian hasil (soal, jawaban, poin per soal) & kunci jawaban untuk siswa: baru dikirim setelah tenggat
asesmen ini DAN kembarannya di kelas lain, kecuali pengaturan `ujian.rincian_hasil` = "langsung"."""

from datetime import timedelta

from django.utils import timezone

from .models import Assessment
from .tests import AssessmentTestBase


class ReviewVisibilityTests(AssessmentTestBase):
    def make_quiz(self, **extra):
        quiz = self.make_assessment(show_answers=True, **extra)
        self.essay.delete()
        return quiz

    def submit(self, quiz, choice=1):
        self.act(self.student, "start", quiz)
        data = {"answers": [{"question": self.mc.id, "choice": choice}]}
        return self.act(self.student, "submit", quiz, data=data)

    def pass_due(self, assessment):
        Assessment.objects.filter(pk=assessment.pk).update(due_at=timezone.now() - timedelta(minutes=1))

    def test_only_total_score_before_due(self):
        quiz = self.make_quiz()
        res = self.submit(quiz)
        self.assertTrue(res.data["review_hidden"])
        self.assertEqual(res.data["questions"], [])
        self.assertFalse(res.data["answers_revealed"])
        self.assertEqual(res.data["attempt"]["auto_score"], 2.0)  # nilai total tetap terlihat
        res = self.act(self.student, "my-attempt", quiz, "get")
        self.assertEqual(res.data["questions"], [])
        self.assertIsNotNone(res.data["review_at"])

    def test_review_and_key_after_due(self):
        quiz = self.make_quiz()
        self.submit(quiz)
        self.pass_due(quiz)
        res = self.act(self.student, "my-attempt", quiz, "get")
        self.assertFalse(res.data["review_hidden"])
        self.assertTrue(res.data["answers_revealed"])
        self.assertEqual(res.data["questions"][0]["correct_choice"], 1)

    def test_twin_in_other_class_delays_review(self):
        quiz = self.make_quiz()
        twin = Assessment.objects.create(
            teaching_assignment=self.other,  # mapel sama, kelas lain
            title="  kuis  html ",  # huruf besar/spasi diabaikan
            due_at=timezone.now() + timedelta(days=1),
            is_published=True,
        )
        self.submit(quiz)
        self.pass_due(quiz)
        res = self.act(self.student, "my-attempt", quiz, "get")
        self.assertTrue(res.data["review_hidden"])
        self.assertFalse(res.data["answers_revealed"])
        # Kembaran yang masih draf tidak menahan.
        Assessment.objects.filter(pk=twin.pk).update(is_published=False)
        res = self.act(self.student, "my-attempt", quiz, "get")
        self.assertTrue(res.data["answers_revealed"])
        # Judul berbeda = bukan kembaran.
        Assessment.objects.filter(pk=twin.pk).update(is_published=True, title="Kuis CSS")
        res = self.act(self.student, "my-attempt", quiz, "get")
        self.assertTrue(res.data["answers_revealed"])

    def test_instant_setting_shows_review_but_not_key(self):
        self.instant_review()
        quiz = self.make_quiz()
        res = self.submit(quiz)
        self.assertFalse(res.data["review_hidden"])
        question = res.data["questions"][0]
        self.assertEqual(question["answer"]["points"], 2.0)
        self.assertIsNone(question["correct_choice"])  # kunci tetap menunggu tenggat
