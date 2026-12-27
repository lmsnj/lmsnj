"""Dokumen ujian susulan & remedial: siapa pesertanya, kehadiran, dan lembar yang tetap benar saat dicetak ulang."""

from datetime import datetime, time, timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role
from apps.common.testing import default_school

from .models import Assessment, Attempt, Question
from .test_readiness import make_user


def at(day, hour, minute=0):
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


class FollowupDocumentsTests(APITestCase):
    def setUp(self):
        school = default_school()
        self.admin = make_user("panitia", Role.ADMIN)
        self.teacher = make_user("guru", Role.TEACHER)
        subject = Subject.objects.create(school=school, code="MTK", name="Matematika")
        classroom = Classroom.objects.create(
            school=school, name="X RPL 1", grade="X", major="RPL", academic_year="2026/2027"
        )
        self.ta = TeachingAssignment.objects.create(
            teacher=self.teacher, subject=subject, classroom=classroom
        )
        self.ani, self.budi, self.cici = (
            make_user(name, Role.STUDENT, nis=str(index), classroom=classroom)
            for index, name in enumerate(("ani", "budi", "cici"), 1)
        )
        self.today = timezone.localdate()
        self.main_day = self.today - timedelta(days=5)
        self.yesterday = self.today - timedelta(days=1)
        self.exam = self.make_exam(self.main_day)

    def make_exam(self, day, **extra):
        exam = Assessment.objects.create(
            teaching_assignment=self.ta, title="SAS - Matematika", opens_at=at(day, 8), due_at=at(day, 12),
            duration_minutes=90, is_published=True, **extra,
        )  # fmt: skip
        Question.objects.create(
            assessment=exam, text="1+1", choices=["1", "2"], correct_choice=1, points=10, order=1
        )
        return exam

    def attempt(self, student, day, score=None, number=1, exam=None, hour=8):
        attempt = Attempt.objects.create(
            assessment=exam or self.exam, student=student, number=number, score=score,
            submitted_at=at(day, hour, 30),
        )  # fmt: skip
        Attempt.objects.filter(pk=attempt.pk).update(started_at=at(day, hour, 5))
        return attempt

    def get(self, kind, day=None, user=None):
        self.client.force_authenticate(user or self.admin)
        return self.client.get(
            reverse("assessment-documents"),
            {"date": (day or self.today).isoformat(), "q": "SAS", "type": kind},
        )

    def people(self, res):
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        return [
            (s["full_name"], s["status"])
            for session in res.data["sessions"]
            for room in session["rooms"]
            for s in room["students"]
        ]

    # --- Susulan ---
    def test_makeup_lists_only_students_who_missed_the_exam(self):
        self.attempt(self.ani, self.main_day, 10)
        self.assertEqual(self.people(self.get("makeup")), [("budi", "absent"), ("cici", "absent")])

    def test_makeup_reprint_keeps_who_attended_and_drops_earlier_makeup(self):
        self.attempt(self.ani, self.main_day, 10)
        self.attempt(self.budi, self.yesterday, 8)
        self.assertEqual(
            self.people(self.get("makeup", self.yesterday)), [("budi", "submitted"), ("cici", "absent")]
        )
        self.assertEqual(self.people(self.get("makeup")), [("cici", "absent")])

    def test_makeup_when_committee_moves_opening_time_to_the_makeup_day(self):
        self.attempt(self.ani, self.main_day, 10)
        Assessment.objects.filter(pk=self.exam.pk).update(
            opens_at=at(self.yesterday, 8), due_at=at(self.yesterday, 12)
        )
        self.attempt(self.budi, self.yesterday, 8)
        self.assertEqual(
            self.people(self.get("makeup", self.yesterday)), [("budi", "submitted"), ("cici", "absent")]
        )

    def test_makeup_same_day_as_main_exam(self):
        exam = self.make_exam(self.yesterday)
        Assessment.objects.filter(pk=self.exam.pk).delete()
        self.attempt(self.ani, self.yesterday, 10, exam=exam)
        self.attempt(self.budi, self.yesterday, 10, exam=exam, hour=11)
        self.assertEqual(
            self.people(self.get("makeup", self.yesterday)), [("budi", "submitted"), ("cici", "absent")]
        )

    def test_makeup_ignores_exam_that_has_not_finished(self):
        self.exam.delete()
        self.make_exam(self.today + timedelta(days=1))
        self.assertEqual(self.people(self.get("makeup", self.today + timedelta(days=2))), [])

    # --- Remedial ---
    def remedial(self, opens, due, **extra):
        Assessment.objects.filter(pk=self.exam.pk).update(
            passing_score=75, remedial_attempts=1, remedial_opens_at=opens, remedial_due_at=due, **extra
        )

    def test_remedial_only_below_kkm_with_its_own_schedule(self):
        self.remedial(at(self.today, 7), at(self.today, 23))
        self.attempt(self.ani, self.main_day, 10)
        self.attempt(self.budi, self.main_day, 4)
        res = self.get("remedial")
        self.assertEqual(self.people(res), [("budi", "absent")])  # cici belum ikut ujian utama = susulan
        session = res.data["sessions"][0]
        self.assertEqual((session["number"], session["time"]), (1, "07.00"))
        self.assertIsNone(session["rooms"][0]["assessment"]["duration_minutes"])  # waktu = sampai tenggat
        self.assertEqual(session["rooms"][0]["assessment"]["opens_at"], at(self.today, 7))
        self.assertEqual(res.data["remedial_dates"], [self.today])
        self.assertEqual(self.people(self.get("remedial", self.yesterday)), [])

    def test_remedial_reprint_keeps_students_who_already_passed(self):
        self.remedial(at(self.yesterday, 7), at(self.today, 23))
        self.attempt(self.ani, self.main_day, 5)
        self.attempt(self.budi, self.main_day, 4)
        self.attempt(self.ani, self.yesterday, 9, number=2)
        self.assertEqual(
            self.people(self.get("remedial", self.yesterday)), [("ani", "submitted"), ("budi", "absent")]
        )
        self.assertEqual(self.people(self.get("remedial")), [("budi", "absent")])

    def test_remedial_without_schedule_and_ungraded_essays_are_reported(self):
        self.remedial(None, at(self.today + timedelta(days=1), 23))
        self.attempt(self.ani, self.main_day, 5)
        self.attempt(self.budi, self.main_day)
        res = self.get("remedial")
        self.assertEqual(self.people(res), [])
        self.assertEqual([(u["classroom"], u["count"]) for u in res.data["unscheduled"]], [("X RPL 1", 1)])
        self.assertEqual(res.data["waiting_grades"], 1)

    # --- Akses ---
    def test_access_and_unknown_type(self):
        self.assertEqual(self.get("makeup", user=self.teacher).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.get("remedial", user=self.ani).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.get("lain").status_code, status.HTTP_400_BAD_REQUEST)
