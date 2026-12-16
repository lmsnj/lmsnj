"""Dokumen ujian (Daftar Hadir, Berita Acara, Daftar Siswa per Lab): sesi, ruang, pengawas, kehadiran, akses."""

from datetime import datetime, time, timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role
from apps.common.testing import default_school

from .exam_documents import exam_name, session_numbers
from .models import Assessment, Attempt
from .test_readiness import make_user


class PureRulesTests(APITestCase):
    def test_session_numbers_follow_time_order(self):
        self.assertEqual(
            session_numbers([time(10, 30), time(8), time(9, 15), time(8)]),
            {time(8): 1, time(9, 15): 2, time(10, 30): 3},
        )

    def test_exam_name_from_titles(self):
        titles = ["SUMATIF AKHIR SEMESTER (SAS) - Matematika", "SUMATIF AKHIR SEMESTER (SAS) - PKN", "Kuis"]
        self.assertEqual(exam_name(titles), "SUMATIF AKHIR SEMESTER (SAS)")
        self.assertEqual(exam_name([]), "")


class ExamDocumentsApiTests(APITestCase):
    def setUp(self):
        school = default_school()
        self.admin = make_user("panitia", Role.ADMIN)
        self.teacher = make_user("guru", Role.TEACHER)
        self.proctor = make_user("pengawas", Role.TEACHER, nip="1987")
        self.day = timezone.localdate() + timedelta(days=1)
        subject = Subject.objects.create(school=school, code="MTK", name="Matematika")
        self.ta = {}
        for name in ("X RPL 1", "X TPTL"):
            classroom = Classroom.objects.create(
                school=school, name=name, grade="X", major=name.split()[1], academic_year="2026/2027"
            )
            self.ta[name] = TeachingAssignment.objects.create(
                teacher=self.teacher, subject=subject, classroom=classroom
            )
        self.ani = make_user("ani", Role.STUDENT, nis="001", classroom=self.ta["X RPL 1"].classroom)
        self.budi = make_user("budi", Role.STUDENT, nis="002", classroom=self.ta["X RPL 1"].classroom)
        make_user("cici", Role.STUDENT, nis="003", classroom=self.ta["X TPTL"].classroom)
        # Hari lain: sesi 08.00 dan 09.15 dipakai panitia, jadi 10.30 = Sesi 3.
        later = self.day + timedelta(days=2)
        self.exam(self.ta["X RPL 1"], later, time(8))
        self.exam(self.ta["X TPTL"], later, time(9, 15))

    def exam(self, ta, day, at, published=True, scheduled=True):
        opens = timezone.make_aware(datetime.combine(day, at))
        return Assessment.objects.create(
            teaching_assignment=ta, title="SUMATIF AKHIR SEMESTER (SAS) - Matematika", opens_at=opens,
            due_at=opens + timedelta(minutes=90), duration_minutes=90, is_published=published,
            scheduled_by=self.admin if scheduled else None,
        )  # fmt: skip

    def get(self, user=None):
        self.client.force_authenticate(user or self.admin)
        return self.client.get(reverse("assessment-documents"), {"date": self.day.isoformat(), "q": "SAS"})

    def test_rooms_grouped_per_session_with_proctors_and_attendance(self):
        rpl = self.exam(self.ta["X RPL 1"], self.day, time(8))
        rpl.proctors.set([self.proctor])
        Attempt.objects.create(assessment=rpl, student=self.ani, submitted_at=timezone.now())
        # X TPTL: draf jadwal panitia ikut dicetak karena belum ada yang terbit; draf guru tidak.
        self.exam(self.ta["X TPTL"], self.day, time(10, 30), published=False)
        self.exam(self.ta["X TPTL"], self.day, time(10, 30), published=False, scheduled=False)
        res = self.get()
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(res.data["exam_name"], "SUMATIF AKHIR SEMESTER (SAS)")
        sessions = res.data["sessions"]
        self.assertEqual([(s["number"], s["time"]) for s in sessions], [(1, "08.00"), (3, "10.30")])
        room = sessions[0]["rooms"][0]
        self.assertEqual(room["classroom"]["name"], "X RPL 1")
        self.assertEqual(room["proctors"], [{"id": self.proctor.id, "full_name": "pengawas", "nip": "1987"}])
        self.assertEqual(
            [(s["nis"], s["status"]) for s in room["students"]], [("001", "submitted"), ("002", "absent")]
        )
        self.assertEqual(len(sessions[1]["rooms"]), 1)
        self.assertFalse(sessions[1]["rooms"][0]["assessment"]["is_published"])
        self.assertIn(self.proctor.id, [t["id"] for t in res.data["teachers"]])

    def test_published_beats_drafts(self):
        self.exam(self.ta["X RPL 1"], self.day, time(8), published=False)
        published = self.exam(self.ta["X RPL 1"], self.day, time(8), scheduled=False)
        rooms = self.get().data["sessions"][0]["rooms"]
        self.assertEqual([r["assessment"]["id"] for r in rooms], [published.id])

    def test_only_exam_committee(self):
        self.assertEqual(self.get(self.teacher).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.get(self.ani).status_code, status.HTTP_403_FORBIDDEN)
