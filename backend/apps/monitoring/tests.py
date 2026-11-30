from datetime import date, datetime, time, timedelta

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.attendance.models import Attendance
from apps.common.testing import default_school
from apps.materials.models import Material
from apps.schedule.models import TeachingSession, TimeSlot, Timetable, TimetableEntry
from apps.school_settings import services as settings_services
from apps.schools.models import Level, School
from apps.tasks.models import Submission, Task

from . import scores, services
from .models import ActivityAction, ActivityLog, LeadershipAccess, Position
from .periods import CUSTOM, MONTH, SEMESTER, WEEK, period_range


def make_user(username, role, school=None, **extra):
    user = User.objects.create_user(
        username=username, password="rahasia123", full_name=username.title(), role=role, **extra
    )
    if role != Role.FOUNDATION:
        user.schools.add(school or default_school())
    return user


def enable(school, code="monitoring"):
    settings_services.set_feature(school, code, True, None)


class ScoreTests(SimpleTestCase):
    def test_rate_is_capped_and_none_without_target(self):
        self.assertEqual(scores.rate(3, 2), 1.0)
        self.assertEqual(scores.rate(1, 4), 0.25)
        self.assertIsNone(scores.rate(5, 0))

    def test_score_redistributes_weight_of_indicators_without_target(self):
        # Presensi 40% tercapai 50%, Materi 60% tanpa target -> hanya presensi yang dihitung.
        self.assertEqual(scores.score([(40, 0.5), (60, None)]), 50.0)
        self.assertEqual(scores.score([(40, 1.0), (60, 0.5)]), 70.0)
        self.assertIsNone(scores.score([(40, None)]))

    def test_status_follows_bands(self):
        bands = [{"label": "Aktif", "min": 75}, {"label": "Kurang", "min": 40}, {"label": "Belum", "min": 0}]
        self.assertEqual(scores.status_for(75, bands), "Aktif")
        self.assertEqual(scores.status_for(74.9, bands), "Kurang")
        self.assertEqual(scores.status_for(0, bands), "Belum")
        self.assertIsNone(scores.status_for(None, bands))
        self.assertEqual(scores.status_level("Kurang", bands), 1)

    def test_normalize_accepts_old_label_format(self):
        rows = scores.normalize_indicators(
            [{"label": "Presensi", "weight": 40}, {"label": "Kuis", "weight": 60}]
        )
        self.assertEqual([r["code"] for r in rows], ["presensi", "kuis"])
        self.assertEqual(rows[1]["target"], 0.5)  # target bawaan indikator


class PeriodTests(SimpleTestCase):
    today = date(2026, 11, 26)  # Kamis

    def test_week_ends_today(self):
        self.assertEqual(period_range(WEEK, self.today), (date(2026, 11, 23), self.today))

    def test_month_and_semester(self):
        self.assertEqual(period_range(MONTH, self.today), (date(2026, 11, 1), self.today))
        self.assertEqual(period_range(SEMESTER, self.today), (date(2026, 7, 1), self.today))
        self.assertEqual(period_range(SEMESTER, date(2027, 2, 1))[0], date(2027, 1, 1))

    def test_custom_range_is_validated(self):
        start, end = date(2026, 10, 1), date(2026, 10, 31)
        self.assertEqual(period_range(CUSTOM, self.today, start, end), (start, end))
        for bad in [(None, end), (end, start), (date(2025, 1, 1), end)]:
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                period_range(CUSTOM, self.today, *bad)


class MonitoringData(APITestCase):
    """Satu guru dengan jadwal Senin (jam 1-2) & Rabu (jam 1) di XI RPL 1."""

    # Pekan lalu yang pasti sudah lewat: Senin .. Ahad.
    monday = timezone.localdate() - timedelta(days=timezone.localdate().weekday() + 7)
    sunday = monday + timedelta(days=6)

    @classmethod
    def setUpTestData(cls):
        cls.school = default_school()
        enable(cls.school)
        cls.admin = make_user("admin1", Role.ADMIN)
        cls.foundation = make_user("yayasan", Role.FOUNDATION)
        cls.teacher = make_user("guru1", Role.TEACHER)
        cls.headmaster = make_user("kepsek", Role.TEACHER)
        LeadershipAccess.objects.create(school=cls.school, user=cls.headmaster, position=Position.HEADMASTER)
        cls.classroom = Classroom.objects.create(
            school=cls.school, name="XI RPL 1", grade="XI", major="RPL", academic_year="2026/2027"
        )
        cls.subject = Subject.objects.create(school=cls.school, code="PWEB", name="Pemrograman Web")
        cls.assignment = TeachingAssignment.objects.create(
            teacher=cls.teacher, subject=cls.subject, classroom=cls.classroom
        )
        cls.student = make_user("siswa1", Role.STUDENT, classroom=cls.classroom)

        timetable = Timetable.objects.create(
            school=cls.school,
            code="UJI",
            academic_year="2026/2027",
            semester="ganjil",
            effective_from=cls.monday - timedelta(days=30),
            is_active=True,
        )
        slots = {}
        for day in (0, 2):
            for period, start in ((1, time(7, 0)), (2, time(7, 45))):
                slots[(day, period)] = TimeSlot.objects.create(
                    timetable=timetable,
                    day=day,
                    period=period,
                    starts_at=start,
                    ends_at=(datetime.combine(date.today(), start) + timedelta(minutes=45)).time(),
                )
        for key in ((0, 1), (0, 2), (2, 1)):  # Senin jam 1-2 = satu pertemuan, Rabu jam 1
            TimetableEntry.objects.create(time_slot=slots[key], teaching_assignment=cls.assignment)

    def url(self, name, *args):
        return reverse(f"monitoring-{name}", args=args)

    def period(self, **extra):
        return {
            "period": CUSTOM,
            "date_from": self.monday.isoformat(),
            "date_to": self.sunday.isoformat(),
            **extra,
        }

    def get(self, user, name, *args, **params):
        self.client.force_authenticate(user)
        return self.client.get(self.url(name, *args), params)

    def record_meeting(self, day):
        starts_at = timezone.make_aware(datetime.combine(day, time(7, 0)))
        session = TeachingSession.objects.create(
            teaching_assignment=self.assignment,
            title="Pertemuan",
            starts_at=starts_at,
            created_by=self.teacher,
        )
        Attendance.objects.create(session=session, student=self.student, status="H", recorded_by=self.teacher)
        return session

    def make_material(self, day):
        material = Material.objects.create(
            teaching_assignment=self.assignment,
            title="Materi",
            material_type="link",
            url="https://contoh.id",
            is_published=True,
            created_by=self.teacher,
        )
        moment = timezone.make_aware(datetime.combine(day, time(9, 0)))
        Material.objects.filter(pk=material.pk).update(created_at=moment)
        return material

    def teacher_row(self, user=None, **params):
        response = self.get(user or self.headmaster, "teachers", **self.period(**params))
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        return next(row for row in response.data["teachers"] if row["id"] == self.teacher.id)


class AccessTests(MonitoringData):
    def test_headmaster_can_open_and_plain_teacher_cannot(self):
        self.assertEqual(self.get(self.headmaster, "summary").status_code, status.HTTP_200_OK)
        response = self.get(self.teacher, "teachers")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.get(self.student, "summary").status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(self.get(self.teacher, "access").data["allowed"])
        self.assertEqual(self.get(self.headmaster, "access").data["position"], "kepala_sekolah")

    def test_feature_off_blocks_everyone(self):
        settings_services.set_feature(self.school, "monitoring", False, None)
        response = self.get(self.headmaster, "summary")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("belum dinyalakan", str(response.data["detail"]))
        self.assertEqual(
            self.get(self.headmaster, "access").data,
            {"allowed": False, "feature": False, "position": None, "can_issue": False},
        )

    def test_positions_follow_setting(self):
        # Admin sekolah tidak termasuk jabatan bawaan; Super Admin termasuk.
        self.assertEqual(self.get(self.admin, "summary").status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.foundation)
        response = self.client.get(self.url("summary"), HTTP_X_SCHOOL=str(self.school.pk))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        settings_services.save_setting(
            self.school, "monitoring.jabatan_akses", "school", None, ["admin_sekolah", "waka_kurikulum"], None
        )
        self.assertEqual(self.get(self.admin, "summary").status_code, status.HTTP_200_OK)
        self.assertEqual(self.get(self.headmaster, "summary").status_code, status.HTTP_403_FORBIDDEN)

    def test_inactive_or_other_school_position_does_not_count(self):
        other = School.objects.create(code="smk-lain", name="SMK Lain", level=Level.SMK)
        enable(other)
        guest = make_user("tamu", Role.TEACHER)
        LeadershipAccess.objects.create(school=other, user=guest, position=Position.HEADMASTER)
        self.assertEqual(self.get(guest, "summary").status_code, status.HTTP_403_FORBIDDEN)
        LeadershipAccess.objects.filter(user=self.headmaster).update(is_active=False)
        self.assertEqual(self.get(self.headmaster, "summary").status_code, status.HTTP_403_FORBIDDEN)

    def test_detail_of_other_school_is_hidden(self):
        other = School.objects.create(code="smk-lain", name="SMK Lain", level=Level.SMK)
        outsider = make_user("guru.lain", Role.TEACHER, school=other)
        self.assertEqual(
            self.get(self.headmaster, "teacher", outsider.id).status_code, status.HTTP_404_NOT_FOUND
        )


class ProgressTests(MonitoringData):
    def test_meetings_come_from_timetable(self):
        row = self.teacher_row()
        self.assertEqual(row["meetings_scheduled"], 2)  # Senin (jam 1-2 digabung) + Rabu
        self.assertEqual(row["meetings_recorded"], 0)
        self.assertEqual(row["score"], 0)
        self.assertEqual(row["status"], "Belum")

        self.record_meeting(self.monday)
        row = self.teacher_row()
        self.assertEqual(row["meetings_recorded"], 1)
        presensi = next(i for i in row["indicators"] if i["code"] == "presensi")
        self.assertEqual(presensi["rate"], 50.0)

    def test_score_uses_weights_from_settings(self):
        self.record_meeting(self.monday)
        self.record_meeting(self.monday + timedelta(days=2))
        self.make_material(self.monday)
        row = self.teacher_row()
        # Presensi 40 x 100% + Materi 20 x 100% (target 1 per pekan), Nilai & Kuis 0.
        self.assertEqual(row["score"], 60.0)
        self.assertEqual(row["status"], "Kurang")

        settings_services.save_setting(
            self.school,
            "monitoring.indikator_guru",
            "school",
            None,
            [{"code": "presensi", "weight": 70}, {"code": "materi", "weight": 30, "target": 2}],
            None,
        )
        row = self.teacher_row()
        self.assertEqual([i["code"] for i in row["indicators"]], ["presensi", "materi"])
        self.assertEqual(row["score"], 85.0)  # 70 x 100% + 30 x 50%
        self.assertEqual(row["status"], "Aktif")

    def test_graded_tasks_count_once_per_task(self):
        task = Task.objects.create(
            teaching_assignment=self.assignment,
            title="Tugas 1",
            due_at=timezone.now(),
            created_by=self.teacher,
        )
        graded_at = timezone.make_aware(datetime.combine(self.monday, time(10, 0)))
        other = make_user("siswa2", Role.STUDENT, classroom=self.classroom)
        for student in (self.student, other):
            Submission.objects.create(
                task=task,
                student=student,
                text_answer="x",
                submitted_at=graded_at,
                score=80,
                graded_by=self.teacher,
                graded_at=graded_at,
            )
        self.assertEqual(self.teacher_row()["counts"]["nilai"], 1)

    def test_filters_and_teacher_without_class(self):
        idle = make_user("guru.baru", Role.TEACHER)
        response = self.get(self.headmaster, "teachers", **self.period())
        rows = {row["id"]: row for row in response.data["teachers"]}
        self.assertIsNone(rows[idle.id]["status"])  # belum punya kelas: tanpa skor
        response = self.get(self.headmaster, "teachers", **self.period(major="TKJ"))
        self.assertEqual(response.data["teachers"], [])

    def test_summary_detail_and_export(self):
        self.record_meeting(self.monday)
        self.make_material(self.monday)
        summary = self.get(self.headmaster, "summary", **self.period()).data
        self.assertEqual(summary["meetings_scheduled"], 2)
        self.assertEqual(summary["attendance_filled_rate"], 50.0)
        self.assertEqual(summary["totals"]["materi"], 1)
        self.assertEqual(len(summary["trend"]), services.TREND_WEEKS)

        # Riwayat memakai waktu presensi DIISI (hari ini), jadi periode diperpanjang sampai hari ini.
        today = timezone.localdate().isoformat()
        detail = self.get(self.headmaster, "teacher", self.teacher.id, **self.period(date_to=today)).data
        self.assertEqual(detail["assignments"][0]["meetings_recorded"], 1)
        titles = {event["title"] for event in detail["history"]}
        self.assertTrue({"Membuat materi", "Mengisi presensi"} <= titles)

        response = self.get(self.headmaster, "export", **self.period())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("spreadsheetml", response["Content-Type"])


class ReportTests(MonitoringData):
    def test_classroom_and_student_report(self):
        task = Task.objects.create(
            teaching_assignment=self.assignment,
            title="Tugas 1",
            due_at=timezone.now() - timedelta(days=1),
            is_published=True,
            created_by=self.teacher,
            max_score=100,
        )
        Task.objects.create(
            teaching_assignment=self.assignment,
            title="Belum dikumpulkan",
            due_at=timezone.now() - timedelta(days=1),
            is_published=True,
            created_by=self.teacher,
        )
        Submission.objects.create(
            task=task,
            student=self.student,
            text_answer="x",
            submitted_at=timezone.now(),
            score=50,
            graded_by=self.teacher,
            graded_at=timezone.now(),
        )
        self.record_meeting(self.monday)
        report = self.get(self.headmaster, "classroom", self.classroom.id, **self.period()).data
        self.assertEqual(report["attendance_rate"], 100.0)
        self.assertEqual(report["subjects"][0]["below_kkm"], 1)  # 50 < KKM 75
        self.assertEqual(report["students_below_kkm"], 1)

        student = self.get(self.headmaster, "student", self.student.id, **self.period()).data
        self.assertTrue(student["subjects"][0]["below_kkm"])
        self.assertEqual([t["title"] for t in student["pending_tasks"]], ["Belum dikumpulkan"])

    def test_alerts(self):
        session = self.record_meeting(self.monday)
        Attendance.objects.filter(session=session).update(status="A")
        data = self.get(self.headmaster, "alerts", **self.period()).data
        self.assertEqual([t["id"] for t in data["idle_teachers"]], [])  # baru saja mengisi presensi
        self.assertEqual(len(data["missing_attendance"]), 1)  # Rabu belum diisi
        self.assertEqual([c["id"] for c in data["stale_classrooms"]], [self.classroom.id])
        self.assertEqual([s["id"] for s in data["low_attendance"]], [self.student.id])


class ActivityLogTests(MonitoringData):
    def test_login_is_logged_only_when_feature_on(self):
        self.client.post(reverse("auth-login"), {"username": "guru1", "password": "rahasia123"})
        self.assertEqual(
            ActivityLog.objects.filter(user=self.teacher, action=ActivityAction.LOGIN).count(), 1
        )

        settings_services.set_feature(self.school, "monitoring", False, None)
        ActivityLog.objects.all().delete()
        response = self.client.post(reverse("auth-login"), {"username": "guru1", "password": "rahasia123"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(ActivityLog.objects.exists())

    def test_material_open_is_logged_once_with_class_and_subject(self):
        material = self.make_material(self.monday)
        self.client.force_authenticate(self.student)
        for _ in range(2):
            response = self.client.post(reverse("material-open", args=[material.id]))
            self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        log = ActivityLog.objects.get(action=ActivityAction.OPEN_MATERIAL)
        self.assertEqual((log.user, log.classroom, log.subject), (self.student, self.classroom, self.subject))

    def test_failed_request_is_not_logged(self):
        self.client.post(reverse("auth-login"), {"username": "guru1", "password": "salah"})
        self.assertFalse(ActivityLog.objects.exists())

    def test_presentation_log_endpoint(self):
        material = self.make_material(self.monday)
        self.client.force_authenticate(self.teacher)
        response = self.client.post(self.url("log"), {"action": "presentasi", "material": material.id})
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(ActivityLog.objects.get().action, ActivityAction.PRESENTATION)
        self.assertEqual(
            self.client.post(self.url("log"), {"action": "hapus"}).status_code, status.HTTP_400_BAD_REQUEST
        )
        history = self.get(self.headmaster, "teacher", self.teacher.id).data["history"]
        self.assertIn("Mode presentasi", {event["title"] for event in history})


class LeadershipAccessTests(MonitoringData):
    def test_admin_manages_positions(self):
        self.client.force_authenticate(self.admin)
        url = reverse("monitoring-leader-list")
        response = self.client.post(url, {"user": self.teacher.id, "position": "waka_kurikulum"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(len(self.client.get(url).data), 2)
        # Sudah punya jabatan / siswa / akun sekolah lain ditolak.
        for user in (self.teacher, self.student):
            response = self.client.post(url, {"user": user.id, "position": "lainnya"})
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        other = School.objects.create(code="smk-lain", name="SMK Lain", level=Level.SMK)
        outsider = make_user("guru.lain", Role.TEACHER, school=other)
        response = self.client.post(url, {"user": outsider.id, "position": "lainnya"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_teacher_cannot_manage_positions(self):
        self.client.force_authenticate(self.headmaster)
        response = self.client.get(reverse("monitoring-leader-list"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
