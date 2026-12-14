"""Jam dibuka asesmen (opens_at): diatur guru di form, atau panitia (admin) lewat Jadwal Ujian."""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role
from apps.common.testing import default_school

from .models import Assessment
from .test_proctoring import ProctoringBase, make_user


class OpensAtTests(ProctoringBase):
    def test_student_cannot_start_before_opens_at(self):
        self.assessment.opens_at = timezone.now() + timedelta(hours=2)
        self.assessment.save()
        response = self.start(self.ani)
        self.assertEqual(response.status_code, 400)
        self.assertIn("baru bisa dikerjakan mulai", str(response.data))
        detail = self.client.get(reverse("assessment-detail", args=[self.assessment.id])).data
        self.assertFalse(detail["is_open"])

    def test_student_can_start_after_opens_at(self):
        self.assessment.opens_at = timezone.now() - timedelta(minutes=1)
        self.assessment.save()
        self.assertEqual(self.start(self.ani).status_code, 200)

    def test_teacher_sets_opens_at_in_form(self):
        self.client.force_authenticate(self.teacher)
        url = reverse("assessment-detail", args=[self.assessment.id])
        opens = timezone.now() + timedelta(hours=1)
        response = self.client.patch(url, {"opens_at": opens.isoformat()}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        late = self.assessment.due_at + timedelta(hours=1)
        response = self.client.patch(url, {"opens_at": late.isoformat()}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("opens_at", response.data)


class ScheduleTests(ProctoringBase):
    def setUp(self):
        super().setUp()
        self.second = Assessment.objects.create(
            teaching_assignment=self.assessment.teaching_assignment,
            title="SAS 2",
            due_at=timezone.now() + timedelta(days=1),
        )
        self.url_schedule = reverse("assessment-schedule")

    def post(self, data, user=None):
        self.client.force_authenticate(user or self.admin)
        return self.client.post(self.url_schedule, data, format="json")

    def test_admin_sets_schedule_for_many(self):
        opens = timezone.now() + timedelta(hours=3)
        due = timezone.now() + timedelta(days=2)
        ids = [self.assessment.id, self.second.id]
        data = {"assessments": ids, "opens_at": opens.isoformat(), "due_at": due.isoformat()}
        response = self.post(data)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["updated"], 2)
        for assessment in Assessment.objects.filter(pk__in=ids):
            self.assertEqual(assessment.opens_at, opens)
            self.assertEqual(assessment.due_at, due)

    def test_clear_opens_at(self):
        Assessment.objects.update(opens_at=timezone.now() + timedelta(hours=1))
        response = self.post({"assessments": [self.second.id], "opens_at": None})
        self.assertEqual(response.status_code, 200)
        self.second.refresh_from_db()
        self.assessment.refresh_from_db()
        self.assertIsNone(self.second.opens_at)
        self.assertIsNotNone(self.assessment.opens_at)

    def test_all_or_nothing_when_opens_after_due(self):
        self.second.due_at = timezone.now() + timedelta(hours=1)
        self.second.save()
        opens = timezone.now() + timedelta(hours=5)
        response = self.post(
            {"assessments": [self.assessment.id, self.second.id], "opens_at": opens.isoformat()}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("SAS 2", str(response.data))
        self.assessment.refresh_from_db()
        self.assertIsNone(self.assessment.opens_at)

    def test_teacher_and_student_forbidden(self):
        data = {"assessments": [self.assessment.id], "opens_at": None}
        self.assertEqual(self.post(data, self.teacher).status_code, 403)
        self.assertEqual(self.post(data, self.ani).status_code, 403)

    def test_other_school_assessment_rejected(self):
        from apps.schools.models import School

        other = School.objects.create(code="mts", name="MTs", level="mts")
        classroom = Classroom.objects.create(
            school=other, name="VII A", grade="VII", major="", academic_year="2026/2027"
        )
        teacher = make_user("guru-mts", Role.TEACHER)
        teacher.schools.set([other])
        subject = Subject.objects.create(school=other, code="IPA", name="IPA")
        assignment = TeachingAssignment.objects.create(teacher=teacher, subject=subject, classroom=classroom)
        foreign = Assessment.objects.create(
            teaching_assignment=assignment, title="X", due_at=timezone.now() + timedelta(days=1)
        )
        response = self.post({"assessments": [foreign.id], "opens_at": None})
        self.assertEqual(response.status_code, 400)

    def test_requires_a_field(self):
        self.assertEqual(self.post({"assessments": [self.assessment.id]}).status_code, 400)


class ScheduleRuleTests(ProctoringBase):
    """Aturan sekolah di Pengaturan Pembelajaran (tab Jadwal Ujian)."""

    def set_rule(self, key, value=True, **scope):
        from apps.school_settings.models import SchoolSetting

        SchoolSetting.objects.create(school=default_school(), key=key, value=value, **scope)

    def patch(self, data):
        self.client.force_authenticate(self.teacher)
        return self.client.patch(reverse("assessment-detail", args=[self.assessment.id]), data, format="json")

    def test_must_schedule_before_publish(self):
        self.assessment.is_published = False
        self.assessment.save()
        self.set_rule("ujian.wajib_jadwal")
        response = self.patch({"is_published": True})
        self.assertEqual(response.status_code, 400)
        self.assertIn("is_published", response.data)
        opens = timezone.now() + timedelta(hours=1)
        self.assertEqual(self.patch({"opens_at": opens.isoformat()}).status_code, 200)
        self.assertEqual(self.patch({"is_published": True}).status_code, 200)
        # Jadwal tidak bisa dikosongkan lagi selama terbit (lewat form maupun panitia).
        self.assertIn("opens_at", self.patch({"opens_at": None}).data)
        self.client.force_authenticate(self.admin)
        url = reverse("assessment-schedule")
        response = self.client.post(
            url, {"assessments": [self.assessment.id], "opens_at": None}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_rule_off_by_default(self):
        self.assessment.is_published = False
        self.assessment.save()
        self.assertEqual(self.patch({"is_published": True}).status_code, 200)

    def test_same_day_rule(self):
        self.set_rule("ujian.satu_hari")
        opens = timezone.now() + timedelta(days=1)
        response = self.patch(
            {"opens_at": opens.isoformat(), "due_at": (opens + timedelta(days=1)).isoformat()}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("due_at", response.data)
        local = timezone.localtime(opens).replace(hour=7, minute=30)
        response = self.patch({"opens_at": local.isoformat(), "due_at": local.replace(hour=12).isoformat()})
        self.assertEqual(response.status_code, 200, response.data)

    def test_same_day_rule_per_subject(self):
        from apps.school_settings.models import Scope

        subject = self.assessment.teaching_assignment.subject
        self.set_rule("ujian.satu_hari", scope=Scope.SUBJECT, scope_id=subject.id)
        opens = timezone.now() + timedelta(days=1)
        self.client.force_authenticate(self.admin)
        data = {
            "assessments": [self.assessment.id],
            "opens_at": opens.isoformat(),
            "due_at": (opens + timedelta(days=2)).isoformat(),
        }
        response = self.client.post(reverse("assessment-schedule"), data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("hari yang sama", str(response.data))


class PublisherRuleTests(ProctoringBase):
    """ujian.penerbit = panitia: guru hanya menyiapkan draf, admin menerbitkan lewat Jadwal Ujian."""

    def setUp(self):
        super().setUp()
        from apps.school_settings.models import SchoolSetting

        SchoolSetting.objects.create(school=default_school(), key="ujian.penerbit", value="panitia")
        self.assessment.is_published = False
        self.assessment.save()

    def test_teacher_cannot_publish_or_unpublish(self):
        self.client.force_authenticate(self.teacher)
        url = reverse("assessment-detail", args=[self.assessment.id])
        response = self.client.patch(url, {"is_published": True}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("panitia", str(response.data))
        self.assertFalse(self.client.get(url).data["publish_by_teacher"])
        # Mengubah info lain tetap boleh.
        self.assertEqual(self.client.patch(url, {"title": "SAS Ganjil"}, format="json").status_code, 200)
        Assessment.objects.filter(pk=self.assessment.pk).update(is_published=True)
        self.assertEqual(self.client.patch(url, {"is_published": False}, format="json").status_code, 400)

    def test_admin_publishes_and_unpublishes(self):
        self.client.force_authenticate(self.admin)
        url = reverse("assessment-publish")
        response = self.client.post(
            url, {"assessments": [self.assessment.id], "publish": True}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assessment.refresh_from_db()
        self.assertTrue(self.assessment.is_published)
        response = self.client.post(
            url, {"assessments": [self.assessment.id], "publish": False}, format="json"
        )
        self.assertEqual(response.data["updated"], 1)
        self.assessment.refresh_from_db()
        self.assertFalse(self.assessment.is_published)

    def test_admin_publish_checks_questions_all_or_nothing(self):
        empty = Assessment.objects.create(
            teaching_assignment=self.assessment.teaching_assignment,
            title="Kosong",
            due_at=timezone.now() + timedelta(days=1),
        )
        self.client.force_authenticate(self.admin)
        data = {"assessments": [self.assessment.id, empty.id], "publish": True}
        response = self.client.post(reverse("assessment-publish"), data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Kosong", str(response.data))
        self.assessment.refresh_from_db()
        self.assertFalse(self.assessment.is_published)

    def test_teacher_cannot_use_publish_endpoint(self):
        self.client.force_authenticate(self.teacher)
        data = {"assessments": [self.assessment.id], "publish": True}
        self.assertEqual(
            self.client.post(reverse("assessment-publish"), data, format="json").status_code, 403
        )


class ScheduleLockTests(ProctoringBase):
    """Jadwal yang diatur panitia terkunci bagi guru sampai diserahkan kembali."""

    def schedule(self, data):
        self.client.force_authenticate(self.admin)
        data = {"assessments": [self.assessment.id], **data}
        return self.client.post(reverse("assessment-schedule"), data, format="json")

    def patch_as_teacher(self, data):
        self.client.force_authenticate(self.teacher)
        return self.client.patch(reverse("assessment-detail", args=[self.assessment.id]), data, format="json")

    def test_teacher_cannot_change_admin_schedule(self):
        opens = timezone.now() + timedelta(hours=2)
        self.assertEqual(self.schedule({"opens_at": opens.isoformat()}).status_code, 200)
        self.assessment.refresh_from_db()
        response = self.patch_as_teacher(
            {"due_at": (self.assessment.due_at + timedelta(hours=1)).isoformat()}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("panitia", str(response.data))
        self.assertEqual(self.patch_as_teacher({"duration_minutes": 30}).status_code, 400)
        # Info lain (judul, KKM, ...) juga terkunci; mengirim ulang nilai yang sama tetap boleh.
        self.assertEqual(self.patch_as_teacher({"title": "SAS Baru"}).status_code, 400)
        self.assertEqual(self.patch_as_teacher({"is_published": False}).status_code, 400)
        same = {"opens_at": opens.isoformat(), "duration_minutes": 60, "title": "SAS", "proctors": []}
        response = self.patch_as_teacher(same)
        self.assertEqual(response.status_code, 200, response.data)
        # Guru juga tidak bisa menghapusnya.
        self.client.force_authenticate(self.teacher)
        url = reverse("assessment-detail", args=[self.assessment.id])
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.assertTrue(response.data["schedule_locked"])
        self.assertEqual(response.data["scheduled_by_name"], "admin")

    def test_release_back_to_teacher(self):
        self.schedule({"duration_minutes": 45})
        response = self.schedule({"release": True})
        self.assertEqual(response.status_code, 200)
        self.assessment.refresh_from_db()
        self.assertIsNone(self.assessment.scheduled_by)
        self.assertEqual(self.assessment.duration_minutes, 45)
        self.assertEqual(self.patch_as_teacher({"duration_minutes": 30}).status_code, 200)
