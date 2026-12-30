from datetime import datetime, time, timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.assessments.models import Assessment, Attempt
from apps.attendance.models import Attendance
from apps.common.testing import default_school
from apps.materials.models import Material, MaterialType
from apps.schedule.models import TeachingSession, TimeSlot, Timetable, TimetableEntry
from apps.schools.models import School
from apps.tasks.models import Submission, Task

PASSWORD = "RahasiaKuat#2026"


def make_user(username, role, **extra):
    user = User.objects.create_user(
        username=username, password=PASSWORD, full_name=username.title(), role=role, **extra
    )
    user.schools.add(default_school())
    return user


class DashboardData(APITestCase):
    """Data uji bersama: dua kelas tahun ini, tugas, pengumpulan, materi."""

    url = reverse("dashboard")

    def setUp(self):
        now = timezone.now()
        self.admin = make_user("admin1", Role.ADMIN)
        self.teacher = make_user("guru1", Role.TEACHER)
        self.other_teacher = make_user("guru2", Role.TEACHER)
        make_user("guru3", Role.TEACHER)  # belum mengampu apa pun
        self.rpl = Classroom.objects.create(
            school=default_school(),
            name="XI RPL 1",
            grade="XI",
            major="RPL",
            academic_year="2026/2027",
            homeroom_teacher=self.teacher,
        )
        tkj = Classroom.objects.create(
            school=default_school(), name="XI TKJ 1", grade="XI", major="TKJ", academic_year="2026/2027"
        )
        Classroom.objects.create(
            school=default_school(), name="X RPL 1", grade="X", major="RPL", academic_year="2025/2026"
        )  # tahun lalu
        web = Subject.objects.create(school=default_school(), code="PWEB", name="Pemrograman Web")
        self.assignment = TeachingAssignment.objects.create(
            teacher=self.teacher, subject=web, classroom=self.rpl
        )
        other = TeachingAssignment.objects.create(teacher=self.other_teacher, subject=web, classroom=tkj)
        self.student = make_user("siswa1", Role.STUDENT, classroom=self.rpl)
        self.student2 = make_user("siswa2", Role.STUDENT, classroom=self.rpl)
        make_user("siswa3", Role.STUDENT)  # belum punya kelas

        def task(title, due, **extra):
            defaults = {"teaching_assignment": self.assignment, "is_published": True, "due_at": now + due}
            return Task.objects.create(title=title, **{**defaults, **extra})

        self.task_soon = task("Segera", timedelta(days=2))
        self.task_later = task("Nanti", timedelta(days=20))
        self.task_late_ok = task("Lewat, boleh telat", timedelta(days=-1))
        task("Lewat, ditutup", timedelta(days=-1), allow_late=False)
        task("Draf", timedelta(days=3), is_published=False)
        task("Kelas lain", timedelta(days=1), teaching_assignment=other)

        # siswa1 mengumpulkan "Segera" (sudah dinilai) dan "Nanti" (belum dinilai).
        Submission.objects.create(
            task=self.task_soon,
            student=self.student,
            text_answer="a",
            submitted_at=now,
            score=45,
            graded_at=now,
        )
        Submission.objects.create(
            task=self.task_later, student=self.student, text_answer="b", submitted_at=now
        )
        self.task_soon.max_score = 50
        self.task_soon.save()

        Material.objects.create(
            teaching_assignment=self.assignment,
            title="Modul 1",
            material_type=MaterialType.LINK,
            url="https://example.com",
            is_published=True,
            created_by=self.teacher,
        )
        Material.objects.create(
            teaching_assignment=self.assignment,
            title="Draf materi",
            material_type=MaterialType.LINK,
            url="https://example.com",
        )

    def get(self, user):
        self.client.force_authenticate(user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        return response.data


class DashboardTests(DashboardData):
    def test_requires_login(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_admin_dashboard(self):
        data = self.get(self.admin)
        self.assertEqual(data["role"], Role.ADMIN)
        self.assertEqual(data["academic_year"], "2026/2027")
        stats = data["stats"]
        self.assertEqual((stats["students"], stats["teachers"], stats["admins"]), (3, 3, 1))
        self.assertEqual(stats["classrooms"], 2)  # hanya tahun ajaran terbaru
        self.assertEqual(stats["submissions_this_week"], 2)
        attention = data["attention"]
        self.assertEqual(attention["students_without_classroom"], 1)
        self.assertEqual(attention["teachers_without_assignment"], 1)
        self.assertEqual(attention["classrooms_without_homeroom"], 1)
        self.assertEqual(attention["classrooms_without_students"], 1)
        self.assertTrue(data["recent_activity"])

    def test_teacher_dashboard(self):
        data = self.get(self.teacher)
        self.assertEqual(data["stats"]["teaching_assignments"], 1)
        self.assertEqual(data["stats"]["students"], 2)
        self.assertEqual(data["stats"]["to_grade"], 1)
        self.assertEqual(data["stats"]["drafts"], 2)  # 1 tugas draf + 1 materi draf
        self.assertEqual(data["homeroom_classes"], ["XI RPL 1"])
        self.assertEqual([item["task_title"] for item in data["to_grade"]], ["Nanti"])
        # Hanya tenggat 7 hari ke depan, milik guru ini, yang terbit.
        upcoming = data["upcoming_tasks"]
        self.assertEqual([t["title"] for t in upcoming], ["Segera"])
        self.assertEqual((upcoming[0]["submission_count"], upcoming[0]["student_count"]), (1, 2))

    def test_other_teacher_sees_only_own_data(self):
        data = self.get(self.other_teacher)
        self.assertEqual(data["stats"]["to_grade"], 0)
        self.assertEqual([t["title"] for t in data["upcoming_tasks"]], ["Kelas lain"])

    def test_student_dashboard(self):
        data = self.get(self.student)
        self.assertEqual(data["classroom_name"], "XI RPL 1")
        # Belum dikumpulkan dan masih bisa: hanya "Lewat, boleh telat" (yang ditutup & draf tidak ikut).
        self.assertEqual([t["title"] for t in data["pending_tasks"]], ["Lewat, boleh telat"])
        self.assertEqual(data["stats"]["overdue"], 1)
        self.assertEqual(data["stats"]["submitted"], 2)
        self.assertEqual(data["stats"]["average"], 90)  # 45/50 -> 90
        self.assertEqual(data["recent_grades"][0]["score"], 45)
        self.assertEqual([m["title"] for m in data["recent_materials"]], ["Modul 1"])

    def test_student_without_submissions(self):
        data = self.get(self.student2)
        self.assertEqual(len(data["pending_tasks"]), 3)
        self.assertEqual(data["pending_tasks"][0]["title"], "Lewat, boleh telat")  # urut tenggat
        self.assertIsNone(data["stats"]["average"])

    def test_student_without_classroom(self):
        data = self.get(User.objects.get(username="siswa3"))
        self.assertIsNone(data["classroom_name"])
        self.assertEqual(data["pending_tasks"], [])


class StatisticsTests(DashboardData):
    """Data grafik Statistik Sekolah memakai data uji yang sama dengan dashboard."""

    url = reverse("dashboard-statistics")

    def test_only_admin(self):
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_statistics(self):
        from apps.attendance.models import Attendance
        from apps.schedule.models import TeachingSession

        session = TeachingSession.objects.create(
            teaching_assignment=self.assignment, title="Pertemuan 1", starts_at=timezone.now()
        )
        Attendance.objects.create(session=session, student=self.student, status="H")
        Attendance.objects.create(session=session, student=self.student2, status="S")

        data = self.get(self.admin)
        self.assertEqual(data["academic_year"], "2026/2027")
        # Hanya kelas tahun ajaran terbaru, urut tingkat lalu nama.
        self.assertEqual(
            [(c["name"], c["count"]) for c in data["students_by_classroom"]],
            [("XI RPL 1", 2), ("XI TKJ 1", 0)],
        )
        self.assertEqual(len(data["submissions_by_week"]), 8)
        self.assertEqual(data["submissions_by_week"][-1]["count"], 2)  # minggu ini
        self.assertEqual(sum(w["count"] for w in data["submissions_by_week"]), 2)
        this_week = data["attendance_by_week"][-1]
        self.assertEqual((this_week["recorded"], this_week["rate"]), (2, 50.0))
        self.assertIsNone(data["attendance_by_week"][0]["rate"])
        grades = {c["name"]: c for c in data["grades_by_classroom"]}
        self.assertEqual((grades["XI RPL 1"]["average"], grades["XI RPL 1"]["graded"]), (90.0, 1))
        self.assertIsNone(grades["XI TKJ 1"]["average"])

    def test_admin_dashboard_card_data(self):
        from apps.announcements.models import Announcement

        Announcement.objects.create(school=default_school(), title="Libur", body="-", author=self.admin)
        Announcement.objects.create(
            school=default_school(), title="Kelas saja", body="-", teaching_assignment=self.assignment
        )
        self.client.force_authenticate(self.admin)
        data = self.client.get(reverse("dashboard")).data
        self.assertEqual(len(data["trends"]["submissions_by_week"]), 8)
        self.assertIsNone(data["trends"]["attendance_rate"])  # belum ada presensi
        self.assertEqual(data["school_announcements"]["count"], 1)  # pengumuman kelas tidak dihitung
        self.assertEqual(data["school_announcements"]["latest"]["title"], "Libur")

    def test_attendance_rate(self):
        from .statistics import attendance_rate

        self.assertIsNone(attendance_rate([{"recorded": 0, "present": 0}]))
        weekly = [
            {"recorded": 4, "present": 4},
            {"recorded": 0, "present": 0},
            {"recorded": 6, "present": 3},
        ]
        self.assertEqual(attendance_rate(weekly), 70.0)

    def test_week_starts(self):
        from datetime import date

        from .statistics import week_starts

        weeks = week_starts(date(2026, 11, 25))  # Rabu
        self.assertEqual(weeks[-1], date(2026, 11, 23))
        self.assertEqual(weeks[0], date(2026, 10, 5))
        self.assertEqual(len(weeks), 8)


class LiveDashboardTests(DashboardData):
    """Beranda Interaktif: agenda, progres, dan pantauan kelas (/api/dashboard/live/)."""

    url = reverse("dashboard-live")

    def setUp(self):
        super().setUp()
        self.today = timezone.localdate()
        self.timetable = Timetable.objects.create(
            school=default_school(),
            code="UJI",
            academic_year="2026/2027",
            semester="ganjil",
            effective_from=self.today - timedelta(days=30),
            is_active=True,
        )
        for period, (start, end) in enumerate([(7, 8), (8, 9), (10, 11)], start=1):
            slot = TimeSlot.objects.create(
                timetable=self.timetable,
                day=self.today.weekday(),
                period=period,
                starts_at=time(start),
                ends_at=time(end),
            )
            # Jam 1-2 PWEB di XI RPL 1; jam 3 kosong.
            if period < 3:
                TimetableEntry.objects.create(time_slot=slot, teaching_assignment=self.assignment)

    def get(self, user):
        self.client.force_authenticate(user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def record_attendance(self):
        start = timezone.make_aware(datetime.combine(self.today, time(7)))
        session = TeachingSession.objects.create(
            teaching_assignment=self.assignment, title="P1", starts_at=start, duration_minutes=60
        )
        Attendance.objects.create(session=session, student=self.student, status="H")
        Attendance.objects.create(session=session, student=self.student2, status="S")

    def test_login_required(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_student_agenda_and_progress(self):
        data = self.get(self.student)
        self.assertEqual(len(data["days"]), 7)
        lessons = data["days"][0]["lessons"]
        self.assertEqual(len(lessons), 1)  # jam 1-2 digabung
        self.assertEqual(lessons[0]["periods"], [1, 2])
        self.assertEqual(lessons[0]["teachers"], [self.teacher.full_name])
        deadlines = [item for day in data["days"] for item in day["deadlines"]]
        # Draf, kelas lain, dan tenggat > 7 hari tidak ikut; "Segera" sudah dikumpulkan.
        self.assertEqual([(d["title"], d["done"]) for d in deadlines], [("Segera", True)])
        subject = data["subjects"][0]
        self.assertEqual((subject["done"], subject["total"]), (0, 1))
        self.assertEqual(subject["next"]["title"], "Modul 1")
        self.assertEqual(data["done_today"], 2)
        self.assertIsNone(data["attendance_rate"])

    def test_student_open_assessments(self):
        now = timezone.now()

        def assessment(title, **extra):
            defaults = {"is_published": True, "due_at": now + timedelta(days=1)}
            return Assessment.objects.create(
                teaching_assignment=self.assignment, title=title, **{**defaults, **extra}
            )

        assessment("Bisa dikerjakan")
        assessment("Belum dibuka", opens_at=now + timedelta(hours=1))
        assessment("Draf", is_published=False)
        assessment("Lewat", due_at=now - timedelta(minutes=1))
        done = assessment("Sudah dikumpulkan")
        Attempt.objects.create(assessment=done, student=self.student, submitted_at=now)
        data = self.get(self.student)
        self.assertEqual([a["title"] for a in data["open_assessments"]], ["Bisa dikerjakan"])

    def test_student_without_classroom(self):
        data = self.get(User.objects.get(username="siswa3"))
        self.assertEqual(data["subjects"], [])
        self.assertTrue(all(not day["lessons"] and not day["deadlines"] for day in data["days"]))

    def test_teacher_sees_own_lessons_and_attendance_state(self):
        self.assertFalse(self.get(self.teacher)["days"][0]["lessons"][0]["recorded"])
        self.record_attendance()
        data = self.get(self.teacher)
        self.assertTrue(data["days"][0]["lessons"][0]["recorded"])
        # 4 tugas terbit x 2 siswa; siswa1 mengumpulkan 2.
        self.assertEqual(data["classes"][self.assignment.id], {"tasks": 4, "submitted": 2, "expected": 8})
        self.assertEqual(self.get(self.other_teacher)["days"][0]["lessons"], [])

    def test_admin_class_board(self):
        self.record_attendance()
        data = self.get(self.admin)
        rows = {row["name"]: row for row in data["classrooms"]}
        self.assertEqual(set(rows), {"XI RPL 1", "XI TKJ 1"})  # kelas tahun lalu tidak ikut
        self.assertEqual(len(rows["XI RPL 1"]["lessons"]), 1)
        self.assertTrue(rows["XI RPL 1"]["lessons"][0]["recorded"])
        self.assertEqual(rows["XI TKJ 1"]["lessons"], [])
        self.assertEqual(data["attendance_today"]["rate"], 50.0)

    def test_without_timetable(self):
        self.timetable.is_active = False
        self.timetable.save()
        for user in (self.student, self.teacher, self.admin):
            self.assertFalse(self.get(user)["has_timetable"])

    def test_other_school_data_is_hidden(self):
        school = School.objects.create(code="lain", name="Sekolah Lain", level="smk")
        outsider = User.objects.create_user(username="adminlain", password=PASSWORD, role=Role.ADMIN)
        outsider.schools.add(school)
        data = self.get(outsider)
        self.assertEqual(data["classrooms"], [])
        self.assertFalse(data["has_timetable"])
