"""Panel pengawas: pantau siswa, tambah waktu, buka kembali, ulang dari awal."""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school

from .models import Assessment, Attempt, AttemptEvent, ProctorAction, Question


def make_user(username, role, **extra):
    user = User.objects.create_user(
        username=username, password="rahasia123", full_name=username, role=role, **extra
    )
    user.schools.add(default_school())
    return user


class ProctoringBase(APITestCase):
    def setUp(self):
        school = default_school()
        self.teacher = make_user("siti", Role.TEACHER)
        self.other_teacher = make_user("budi", Role.TEACHER)
        self.admin = make_user("admin", Role.ADMIN)
        classroom = Classroom.objects.create(
            school=school, name="X RPL 1", grade="X", major="RPL", academic_year="2026/2027"
        )
        other_class = Classroom.objects.create(
            school=school, name="X RPL 2", grade="X", major="RPL", academic_year="2026/2027"
        )
        subject = Subject.objects.create(school=school, code="BIN", name="Bahasa Indonesia")
        assignment = TeachingAssignment.objects.create(
            teacher=self.teacher, subject=subject, classroom=classroom
        )
        TeachingAssignment.objects.create(teacher=self.other_teacher, subject=subject, classroom=other_class)
        self.ani = make_user("ani", Role.STUDENT, classroom=classroom)
        self.bayu = make_user("bayu", Role.STUDENT, classroom=classroom)
        self.cici = make_user("cici", Role.STUDENT, classroom=classroom)
        self.outsider = make_user("dodi", Role.STUDENT, classroom=other_class)
        self.assessment = Assessment.objects.create(
            teaching_assignment=assignment, title="SAS", due_at=timezone.now() + timedelta(days=1),
            duration_minutes=60, is_published=True, max_violations=3,
        )  # fmt: skip
        self.questions = [
            Question.objects.create(
                assessment=self.assessment,
                order=n,
                text=f"Soal {n}",
                choices=["A", "B", "C"],
                correct_choice=0,
            )
            for n in range(1, 4)
        ]

    def url(self, name):
        return reverse(f"assessment-{name}", args=[self.assessment.id])

    def as_student(self, student):
        self.client.force_authenticate(student)

    def start(self, student):
        self.as_student(student)
        return self.client.post(self.url("start"), {}, format="json")

    def answers(self, *choices):
        return [{"question": q.id, "choice": c} for q, c in zip(self.questions, choices)]

    def proctor(self, action, students, minutes=None, user=None):
        self.client.force_authenticate(user or self.teacher)
        data = {"action": action, "students": [s.id for s in students]}
        if minutes is not None:
            data["minutes"] = minutes
        return self.client.post(self.url("proctor"), data, format="json")

    def monitor_rows(self, user=None):
        self.client.force_authenticate(user or self.teacher)
        res = self.client.get(self.url("monitor"))
        self.assertEqual(res.status_code, 200, res.data)
        return {row["student"]["username"]: row["attempt"] for row in res.data["rows"]}


class ProctoringTests(ProctoringBase):
    def test_monitor_shows_progress_per_student(self):
        self.start(self.ani)
        res = self.client.post(
            self.url("draft"), {"answers": [*self.answers(1, None), {"question": self.questions[2].id, "choice": None, "flagged": True}]},
            format="json",
        )  # fmt: skip
        self.assertEqual(res.status_code, 200)
        self.assertIn("deadline", res.data)
        self.start(self.bayu)
        self.client.post(self.url("submit"), {"answers": self.answers(0, 0, 0)}, format="json")

        rows = self.monitor_rows()
        self.assertEqual(set(rows), {"ani", "bayu", "cici"})  # siswa kelas lain tidak ikut
        self.assertIsNone(rows["cici"])
        self.assertEqual(rows["ani"]["status"], "in_progress")
        self.assertEqual((rows["ani"]["answered"], rows["ani"]["flagged"]), (1, 1))
        self.assertTrue(rows["ani"]["online"])
        self.assertEqual(rows["bayu"]["status"], "submitted")
        self.assertEqual(rows["bayu"]["answered"], 3)
        self.assertFalse(rows["bayu"]["online"])

    def test_access_only_team_teacher_and_admin(self):
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(self.client.get(self.url("monitor")).status_code, 404)
        self.assertEqual(self.proctor("reset", [self.ani], user=self.other_teacher).status_code, 404)
        self.as_student(self.ani)
        self.assertEqual(self.client.get(self.url("monitor")).status_code, 403)
        self.monitor_rows(user=self.admin)

    def test_add_time_extends_deadline_even_past_due(self):
        self.start(self.ani)
        attempt = Attempt.objects.get(student=self.ani)
        before = attempt.deadline
        res = self.proctor("add_time", [self.ani], minutes=10)
        self.assertEqual(res.status_code, 200, res.data)
        attempt.refresh_from_db()
        self.assertEqual(attempt.deadline, before + timedelta(minutes=10))
        self.assertEqual(ProctorAction.objects.get().kind, "add_time")

        # Waktu sudah habis (siswa offline): dihitung dari sekarang, boleh melewati tenggat asesmen.
        Attempt.objects.filter(pk=attempt.pk).update(started_at=timezone.now() - timedelta(hours=3))
        Assessment.objects.filter(pk=self.assessment.pk).update(due_at=timezone.now() - timedelta(minutes=1))
        self.proctor("add_time", [self.ani], minutes=5)
        attempt.refresh_from_db()
        remaining = attempt.deadline - timezone.now()
        self.assertTrue(timedelta(minutes=4) < remaining <= timedelta(minutes=6), remaining)
        # Siswa mengumpulkan dalam tambahan waktu: tidak terlambat.
        self.as_student(self.ani)
        res = self.client.post(self.url("submit"), {"answers": self.answers(0)}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        attempt.refresh_from_db()
        self.assertFalse(attempt.is_late)

    def test_add_time_rejected_for_not_started_and_bulk_skips(self):
        res = self.proctor("add_time", [self.ani], minutes=10)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.proctor("add_time", [self.ani], minutes=0).status_code, 400)
        self.start(self.bayu)
        res = self.proctor("add_time", [self.ani, self.bayu], minutes=10)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["done"], 1)
        self.assertIn("ani", res.data["detail"])
        self.assertEqual(self.proctor("add_time", [self.outsider], minutes=5).status_code, 400)

    def test_reopen_restores_answers_and_resets_violations(self):
        self.start(self.ani)
        for _ in range(3):
            self.client.post(self.url("draft"), {"answers": self.answers(2, 1)}, format="json")
            self.client.post(self.url("violation"), {"kind": "hidden"}, format="json")
        attempt = Attempt.objects.get(student=self.ani)
        self.assertTrue(attempt.auto_submitted)

        res = self.proctor("reopen", [self.ani], minutes=10)
        self.assertEqual(res.status_code, 200, res.data)
        attempt.refresh_from_db()
        self.assertIsNone(attempt.submitted_at)
        self.assertEqual((attempt.violation_count, attempt.auto_submitted), (0, False))
        self.assertEqual(attempt.answers.count(), 0)
        self.assertEqual(AttemptEvent.objects.filter(attempt=attempt).count(), 3)  # catatan tetap ada

        # Siswa melanjutkan dengan jawaban lamanya, lalu mengumpulkan lagi.
        res = self.start(self.ani)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            {d["question"]: d["choice"] for d in res.data["draft"]},
            {self.questions[0].id: 2, self.questions[1].id: 1},
        )
        res = self.client.post(self.url("submit"), {"answers": self.answers(0, 0, 0)}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        attempt.refresh_from_db()
        self.assertEqual(attempt.score, 3)

        self.assertEqual(self.proctor("reopen", [self.bayu]).status_code, 400)  # belum mulai

    def test_reopen_after_time_up_gives_time(self):
        self.start(self.ani)
        self.client.post(self.url("submit"), {"answers": self.answers(0)}, format="json")
        Attempt.objects.filter(student=self.ani).update(started_at=timezone.now() - timedelta(hours=2))
        self.proctor("reopen", [self.ani])
        attempt = Attempt.objects.get(student=self.ani)
        self.assertGreater(attempt.deadline, timezone.now() + timedelta(minutes=4))

    def test_reset_deletes_attempt_so_student_starts_fresh(self):
        self.start(self.ani)
        self.client.post(self.url("submit"), {"answers": self.answers(0, 1, 2)}, format="json")
        res = self.proctor("reset", [self.ani])
        self.assertEqual(res.status_code, 200, res.data)
        self.assertFalse(Attempt.objects.filter(student=self.ani).exists())
        self.assertEqual(ProctorAction.objects.get().student, self.ani)
        res = self.start(self.ani)
        self.assertEqual(res.data["attempt"]["status"], "in_progress")
        self.assertEqual(res.data["draft"], [])

        # Setelah tenggat lewat siswa tidak bisa mulai lagi, jadi reset ditolak.
        Assessment.objects.filter(pk=self.assessment.pk).update(due_at=timezone.now() - timedelta(minutes=1))
        res = self.proctor("reset", [self.ani])
        self.assertEqual(res.status_code, 400)
        self.assertTrue(Attempt.objects.filter(student=self.ani).exists())


class DeviceLockTests(ProctoringBase):
    """Kunci satu perangkat (`Assessment.lock_device`)."""

    def setUp(self):
        super().setUp()
        Assessment.objects.filter(pk=self.assessment.pk).update(lock_device=True)

    def post(self, name, device, **data):
        return self.client.post(self.url(name), {**data, "device": device}, format="json")

    def test_attempt_bound_to_first_device(self):
        self.as_student(self.ani)
        self.assertEqual(self.post("start", "lab-12").status_code, 200)
        self.assertEqual(Attempt.objects.get(student=self.ani).device_id, "lab-12")
        self.assertEqual(self.post("draft", "lab-12", answers=self.answers(1)).status_code, 200)
        # Perangkat lain (HP) ditolak di semua jalur dan dicatat untuk pengawas.
        self.assertEqual(self.post("start", "hp").status_code, 409)
        self.assertEqual(self.client.get(self.url("my-attempt"), {"device": "hp"}).status_code, 409)
        self.assertEqual(self.post("draft", "hp", answers=self.answers(2)).status_code, 409)
        self.assertEqual(self.post("violation", "hp", kind="hidden").status_code, 409)
        self.assertEqual(self.post("submit", "hp", answers=self.answers(2)).status_code, 409)
        self.assertEqual(self.post("draft", "", answers=self.answers(2)).status_code, 409)
        attempt = Attempt.objects.get(student=self.ani)
        self.assertIsNone(attempt.submitted_at)
        self.assertEqual(attempt.draft_answers[0]["choice"], 1)
        self.assertIsNotNone(self.monitor_rows()["ani"]["other_device_at"])
        # Perangkat asli tetap jalan, termasuk melanjutkan lewat my-attempt.
        self.as_student(self.ani)
        self.assertEqual(self.client.get(self.url("my-attempt"), {"device": "lab-12"}).status_code, 200)
        self.assertEqual(self.post("submit", "lab-12", answers=self.answers(0)).status_code, 200)
        # Setelah dikumpulkan, hasil boleh dilihat dari perangkat mana pun.
        self.assertEqual(self.client.get(self.url("my-attempt"), {"device": "hp"}).status_code, 200)

    def test_proctor_unlock_moves_to_next_device(self):
        self.as_student(self.ani)
        self.post("start", "lab-12")
        self.post("draft", "lab-12", answers=self.answers(1, 2))
        res = self.proctor("unlock", [self.ani])
        self.assertEqual(res.status_code, 200, res.data)
        self.assertFalse(self.monitor_rows()["ani"]["device_locked"])
        self.as_student(self.ani)
        res = self.post("start", "lab-07")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data["draft"]), 2)  # jawaban ikut pindah
        self.assertEqual(self.post("draft", "lab-12", answers=self.answers(0)).status_code, 409)
        self.assertEqual(ProctorAction.objects.get().kind, "unlock")

    def test_without_lock_any_device_allowed(self):
        Assessment.objects.filter(pk=self.assessment.pk).update(lock_device=False)
        self.as_student(self.ani)
        self.post("start", "lab-12")
        self.assertEqual(self.post("draft", "hp", answers=self.answers(1)).status_code, 200)
        self.assertEqual(Attempt.objects.get(student=self.ani).device_id, "")


class ChosenProctorTests(ProctoringBase):
    """Guru lain yang ditunjuk sebagai pengawas."""

    def test_chosen_teacher_can_proctor_but_not_edit(self):
        # Guru tim memilih pengawas lewat form asesmen.
        self.client.force_authenticate(self.teacher)
        res = self.client.get(reverse("assessment-proctor-options"))
        self.assertIn(self.other_teacher.id, [t["id"] for t in res.data])
        res = self.client.patch(
            reverse("assessment-detail", args=[self.assessment.id]),
            {"proctors": [self.other_teacher.id]},
            format="json",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["proctor_names"], ["budi"])
        # Siswa tidak dipilih sebagai pengawas.
        res = self.client.patch(
            reverse("assessment-detail", args=[self.assessment.id]),
            {"proctors": [self.ani.id]},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

        self.start(self.ani)
        self.client.force_authenticate(self.other_teacher)
        res = self.client.get(reverse("assessment-proctoring"))
        self.assertEqual(
            [(r["id"], r["is_proctor"], r["started"]) for r in res.data], [(self.assessment.id, True, 1)]
        )
        rows = self.monitor_rows(user=self.other_teacher)
        self.assertEqual(rows["ani"]["status"], "in_progress")
        self.assertEqual(
            self.proctor("add_time", [self.ani], minutes=5, user=self.other_teacher).status_code, 200
        )
        self.assertEqual(ProctorAction.objects.get().actor, self.other_teacher)
        # Tetap tidak bisa melihat/mengubah asesmen, soal, atau hasil.
        detail = reverse("assessment-detail", args=[self.assessment.id])
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.patch(detail, {"title": "X"}, format="json").status_code, 404)
        self.assertEqual(self.client.get(self.url("questions")).status_code, 404)
        self.assertEqual(self.client.get(self.url("results")).status_code, 404)

    def test_not_chosen_teacher_and_student_see_nothing(self):
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(self.client.get(reverse("assessment-proctoring")).data, [])
        self.assertEqual(self.client.get(self.url("monitor")).status_code, 404)
        self.as_student(self.ani)
        self.assertEqual(self.client.get(reverse("assessment-proctoring")).status_code, 403)
        res = self.client.get(reverse("assessment-detail", args=[self.assessment.id]))
        self.assertNotIn("proctors", res.data)

    def test_team_teacher_and_admin_list(self):
        Assessment.objects.filter(pk=self.assessment.pk).update(due_at=timezone.now() - timedelta(days=5))
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get(reverse("assessment-proctoring")).data, [])  # sudah lama lewat
        Assessment.objects.filter(pk=self.assessment.pk).update(due_at=timezone.now() + timedelta(hours=2))
        res = self.client.get(reverse("assessment-proctoring"))
        self.assertEqual((res.data[0]["is_proctor"], res.data[0]["student_count"]), (False, 3))
        self.client.force_authenticate(self.admin)
        self.assertEqual(len(self.client.get(reverse("assessment-proctoring")).data), 1)

    def test_list_has_schedule_and_remedial_window(self):
        now = timezone.now()
        url = reverse("assessment-proctoring")
        self.assessment.opens_at = now - timedelta(days=5, hours=2)
        self.assessment.due_at = now - timedelta(days=5)
        self.assessment.remedial_attempts = 1
        self.assessment.remedial_opens_at = now + timedelta(hours=1)
        self.assessment.remedial_due_at = now + timedelta(hours=5)
        self.assessment.save()
        for number in (1, 2, 3):
            Attempt.objects.create(assessment=self.assessment, student=self.ani, number=number)
        self.client.force_authenticate(self.teacher)
        rows = self.client.get(url).data
        self.assertEqual([r["phase"] for r in rows], ["remedial"])  # ujian utamanya sudah lama lewat
        self.assertEqual(rows[0]["opens_at"], self.assessment.remedial_opens_at)
        self.assertEqual((rows[0]["grade"], rows[0]["student_count"], rows[0]["started"]), ("X", 3, 1))

        self.assessment.due_at = now + timedelta(hours=1)
        self.assessment.save()
        rows = self.client.get(url).data
        self.assertEqual([(r["phase"], r["started"]) for r in rows], [("main", 1), ("remedial", 1)])
