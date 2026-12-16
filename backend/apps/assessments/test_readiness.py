"""Kesiapan Ujian (panitia): kelas tanpa asesmen terbit, ganda, jam beda sesi, soal tanpa kunci, hak akses."""

from datetime import datetime, time, timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school
from apps.school_settings.models import SchoolSetting, Scope

from .models import Assessment, Attempt, Question
from .readiness import row_issues, session_of


def make_user(username, role, **extra):
    user = User.objects.create_user(username=username, password="x", full_name=username, role=role, **extra)
    user.schools.add(default_school())
    return user


class SessionRulesTests(APITestCase):
    def test_session_of_needs_dominant_time(self):
        self.assertEqual(session_of([time(8), time(8), time(8), time(8), time(10, 30)]), time(8))
        self.assertIsNone(session_of([time(8), time(10, 30)]))
        self.assertIsNone(session_of([]))

    def test_row_issues(self):
        ok = {"question_count": 25, "missing_keys": 0, "opens_time": time(8)}
        self.assertEqual(row_issues([], time(8)), ["missing"])
        self.assertEqual(row_issues([ok], time(8)), [])
        self.assertEqual(row_issues([ok, ok], time(8)), ["multiple"])
        self.assertEqual(row_issues([{**ok, "opens_time": time(10, 30)}], time(8)), ["time"])
        self.assertEqual(row_issues([{**ok, "missing_keys": 2}], None), ["no_key"])


class ReadinessApiTests(APITestCase):
    def setUp(self):
        school = default_school()
        self.admin = make_user("panitia", Role.ADMIN)
        self.teacher = make_user("guru", Role.TEACHER)
        self.day = timezone.localdate() + timedelta(days=1)
        year = "2026/2027"
        pkn = Subject.objects.create(school=school, code="PKN", name="Pendidikan Pancasila")
        mtk = Subject.objects.create(school=school, code="MTK", name="Matematika")
        self.classes = {}
        for name, major in (("X RPL 1", "RPL"), ("X TPTL", "TPTL"), ("X TKJ 1", "TKJ")):
            classroom = Classroom.objects.create(
                school=school, name=name, grade="X", major=major, academic_year=year
            )
            self.classes[name] = {
                "pkn": TeachingAssignment.objects.create(
                    teacher=self.teacher, subject=pkn, classroom=classroom
                ),
                "mtk": TeachingAssignment.objects.create(
                    teacher=self.teacher, subject=mtk, classroom=classroom
                ),
            }
        make_user("siswa", Role.STUDENT, classroom=self.classes["X RPL 1"]["pkn"].classroom)
        # Sesi kelas dari jadwal panitia hari lain: X RPL 1 & X TKJ 1 pukul 08.00, X TPTL pukul 10.30.
        later = self.day + timedelta(days=3)
        for name, hour in (("X RPL 1", time(8)), ("X TKJ 1", time(8)), ("X TPTL", time(10, 30))):
            self.exam(self.classes[name]["mtk"], later, hour, scheduled=True)

    def exam(self, ta, day, at, scheduled=False, published=True, questions=2, key=True):
        opens = timezone.make_aware(datetime.combine(day, at))
        a = Assessment.objects.create(
            teaching_assignment=ta, title="SUMATIF AKHIR SEMESTER (SAS)", opens_at=opens,
            due_at=opens + timedelta(minutes=75), duration_minutes=75, is_published=published,
            scheduled_by=self.admin if scheduled else None,
        )  # fmt: skip
        for n in range(questions):
            Question.objects.create(
                assessment=a, order=n, text="?", choices=["A", "B"], correct_choice=0 if key or n else None
            )
        return a

    def get(self, **params):
        self.client.force_authenticate(self.admin)
        return self.client.get(
            reverse("assessment-readiness"), {"date": self.day.isoformat(), "q": "SAS", **params}
        )

    def test_marks_missing_duplicate_wrong_time_and_ok(self):
        rpl, tptl, tkj = (self.classes[n]["pkn"] for n in ("X RPL 1", "X TPTL", "X TKJ 1"))
        good = self.exam(rpl, self.day, time(8), scheduled=True)
        Attempt.objects.create(assessment=good, student=User.objects.get(username="siswa"))
        self.exam(tptl, self.day, time(8))  # salinan guru: jam kelas asal, bukan sesi X TPTL
        self.exam(tptl, self.day, time(8))  # tersalin dua kali
        self.exam(tkj, self.day, time(8), scheduled=True, published=False, questions=0)  # cangkang kosong
        res = self.get()
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        rows = {r["classroom"]["name"]: r for r in res.data["rows"]}
        self.assertEqual(set(rows), {"X RPL 1", "X TPTL", "X TKJ 1"})  # MTK tidak ujian di tanggal ini
        self.assertEqual(rows["X RPL 1"]["issues"], [])
        self.assertEqual((rows["X RPL 1"]["session"], rows["X RPL 1"]["students"]), ("08.00", 1))
        self.assertEqual(rows["X RPL 1"]["assessments"][0]["started"], 1)
        self.assertEqual(rows["X TPTL"]["session"], "10.30")
        self.assertEqual(rows["X TPTL"]["issues"], ["multiple", "time"])
        self.assertEqual(rows["X TKJ 1"]["issues"], ["missing"])

    def test_planned_class_without_any_assessment_and_missing_key(self):
        self.exam(self.classes["X RPL 1"]["pkn"], self.day, time(8), scheduled=True, key=False)
        rows = {r["classroom"]["name"]: r for r in self.get().data["rows"]}
        self.assertEqual(rows["X RPL 1"]["issues"], ["no_key"])
        # Mapel dijadwalkan panitia untuk tingkat X, jadi kelas X lain ikut muncul walau belum punya asesmen.
        self.assertEqual(rows["X TPTL"]["issues"], ["missing"])
        self.assertEqual(rows["X TPTL"]["assessments"], [])

    def test_draft_without_open_time_due_today_is_not_an_exam(self):
        # Draf guru (mis. "Kompetensi Keahlian") tanpa jam dibuka, kebetulan bertenggat di hari ujian lain.
        draft = self.exam(self.classes["X RPL 1"]["pkn"], self.day, time(8), published=False)
        draft.opens_at = None
        draft.save()
        self.assertEqual(self.get(q="").data["rows"], [])
        # Jika kelas-mapel itu memang ujian hari itu, draf tetap ditampilkan di barisnya.
        self.exam(self.classes["X RPL 1"]["pkn"], self.day, time(8), scheduled=True)
        rows = {r["classroom"]["name"]: r for r in self.get(q="").data["rows"]}
        self.assertEqual(rows["X RPL 1"]["issues"], [])
        self.assertEqual(len(rows["X RPL 1"]["assessments"]), 2)

    def test_subject_not_examined_is_left_out(self):
        SchoolSetting.objects.create(
            school=default_school(), scope=Scope.SUBJECT, scope_id=self.classes["X RPL 1"]["pkn"].subject_id,
            key="ujian.diujikan", value=False,
        )  # fmt: skip
        self.exam(self.classes["X RPL 1"]["pkn"], self.day, time(8), scheduled=True)
        self.assertEqual(self.get().data["rows"], [])

    def test_bad_date_and_access(self):
        self.assertEqual(self.get(date="16-12-2026").status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(self.teacher)  # guru bukan panitia
        self.assertEqual(
            self.client.get(reverse("assessment-readiness")).status_code, status.HTTP_403_FORBIDDEN
        )
