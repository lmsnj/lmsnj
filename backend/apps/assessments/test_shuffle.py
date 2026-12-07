"""Acak urutan soal & pilihan PG per siswa: urutan tetap per pengerjaan, beda antar siswa, nilai tidak berubah."""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school

from .models import Assessment, Attempt, Question
from .shuffle import question_order


def make_user(username, role, **extra):
    user = User.objects.create_user(
        username=username, password="rahasia123", full_name=username, role=role, **extra
    )
    user.schools.add(default_school())
    return user


class ShuffleTests(APITestCase):
    def setUp(self):
        school = default_school()
        teacher = make_user("siti", Role.TEACHER)
        classroom = Classroom.objects.create(
            school=school, name="X RPL 1", grade="X", major="RPL", academic_year="2026/2027"
        )
        subject = Subject.objects.create(school=school, code="BIN", name="Bahasa Indonesia")
        assignment = TeachingAssignment.objects.create(teacher=teacher, subject=subject, classroom=classroom)
        self.students = [make_user(f"siswa{n}", Role.STUDENT, classroom=classroom) for n in range(6)]
        self.assessment = Assessment.objects.create(
            teaching_assignment=assignment, title="SAS", due_at=timezone.now() + timedelta(days=1),
            is_published=True, shuffle_questions=True, shuffle_choices=True,
        )  # fmt: skip
        for n in range(1, 13):
            # Soal 5-7 = satu grup stimulus; harus tetap berurutan.
            Question.objects.create(
                assessment=self.assessment, order=n, text=f"Soal {n}", group="G1" if 5 <= n <= 7 else "",
                choices=["A", "B", "C", "D", "E"], correct_choice=n % 5,
            )  # fmt: skip
        Question.objects.create(assessment=self.assessment, order=13, kind="essay", text="Esai")

    def start(self, student):
        self.client.force_authenticate(student)
        res = self.client.post(reverse("assessment-start", args=[self.assessment.id]), {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        return res.data["questions"]

    def test_order_stable_per_student_and_differs_between_students(self):
        first = self.start(self.students[0])
        again = self.start(self.students[0])
        self.assertEqual([q["id"] for q in first], [q["id"] for q in again])
        self.assertEqual([q["choice_order"] for q in first], [q["choice_order"] for q in again])
        orders = {tuple(q["id"] for q in self.start(student)) for student in self.students}
        self.assertGreater(len(orders), 1)
        # Semua soal tetap ada, grup tetap berurutan.
        texts = [q["text"] for q in first]
        self.assertEqual(sorted(texts), sorted(Question.objects.values_list("text", flat=True)))
        start = texts.index("Soal 5")
        self.assertEqual(texts[start : start + 3], ["Soal 5", "Soal 6", "Soal 7"])
        # Pilihan: permutasi lengkap untuk PG, tidak ada untuk esai.
        for q in first:
            if q["kind"] == "choice":
                self.assertEqual(sorted(q["choice_order"]), [0, 1, 2, 3, 4])
                self.assertEqual(q["choices"], ["A", "B", "C", "D", "E"])  # isi tetap urutan asli
            else:
                self.assertIsNone(q["choice_order"])

    def test_without_shuffle_original_order(self):
        Assessment.objects.filter(pk=self.assessment.pk).update(
            shuffle_questions=False, shuffle_choices=False
        )
        questions = self.start(self.students[0])
        self.assertEqual([q["order"] for q in questions], list(range(1, 14)))
        self.assertTrue(all(q["choice_order"] is None for q in questions))

    def test_answers_use_original_index(self):
        questions = self.start(self.students[0])
        answers = [
            {"question": q["id"], "choice": Question.objects.get(pk=q["id"]).correct_choice}
            for q in questions
            if q["kind"] == "choice"
        ]
        res = self.client.post(
            reverse("assessment-submit", args=[self.assessment.id]), {"answers": answers}, format="json"
        )
        self.assertEqual(res.status_code, 200, res.data)
        attempt = Attempt.objects.get(student=self.students[0])
        points = list(attempt.answers.exclude(choice=None).values_list("points", flat=True))
        self.assertEqual(len(points), 12)
        self.assertTrue(all(p == 1 for p in points))

    def test_question_order_keeps_groups(self):
        class Q:
            def __init__(self, n, group=""):
                self.n, self.group = n, group

        items = [Q(1), Q(2, "A"), Q(3, "A"), Q(4), Q(5, "B"), Q(6, "B"), Q(7)]
        for seed in range(20):
            order = [q.n for q in question_order(items, seed)]
            self.assertEqual(sorted(order), list(range(1, 8)))
            self.assertEqual(order[order.index(2) + 1], 3)
            self.assertEqual(order[order.index(5) + 1], 6)
