from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from apps.academics.models import Classroom, TeachingAssignment
from apps.accounts.models import Role
from apps.school_settings import services as settings_services
from apps.schedule.models import TimetableEntry

from .letters import format_number, normalize_whatsapp
from .models import LeadershipAccess, Position, TeacherContact, WarningLetter
from .tests import MonitoringData, make_user


class JpTests(MonitoringData):
    def test_jp_counts_lesson_hours_not_meetings(self):
        row = self.teacher_row()
        self.assertEqual(row["jp"]["scheduled"], 3)  # Senin jam 1-2 + Rabu jam 1
        self.assertEqual(row["jp"]["recorded"], 0)
        self.record_meeting(self.monday)
        row = self.teacher_row()
        self.assertEqual((row["jp"]["recorded"], row["jp"]["rate"]), (2, 66.7))
        # Belum ada Distribusi JP: JP per pekan = jam di jadwal mingguan.
        self.assertEqual((row["jp"]["weekly"], row["jp"]["weekly_source"]), (3, "jadwal"))
        self.assertEqual(row["jp"]["official"], 3)

        TeachingAssignment.objects.filter(pk=self.assignment.pk).update(weekly_hours=4)
        row = self.teacher_row()
        self.assertEqual((row["jp"]["weekly"], row["jp"]["weekly_source"]), (4, "distribusi"))

    def test_combined_class_is_counted_once(self):
        other = Classroom.objects.create(
            school=self.school, name="XI RPL 2", grade="XI", major="RPL", academic_year="2026/2027"
        )
        combined = TeachingAssignment.objects.create(
            teacher=self.teacher, subject=self.subject, classroom=other
        )
        for entry in TimetableEntry.objects.filter(teaching_assignment=self.assignment):
            TimetableEntry.objects.create(time_slot=entry.time_slot, teaching_assignment=combined)
        self.assertEqual(self.teacher_row()["jp"]["scheduled"], 3)

    def test_jp_indicator_and_alert(self):
        settings_services.save_setting(
            self.school, "monitoring.indikator_guru", "school", None, [{"code": "jp", "weight": 100}], None
        )
        self.record_meeting(self.monday)
        self.assertEqual(self.teacher_row()["score"], 66.7)
        alerts = self.get(self.headmaster, "alerts", **self.period()).data
        self.assertEqual([t["id"] for t in alerts["low_jp"]], [self.teacher.id])  # 66,7% < 80%
        summary = self.get(self.headmaster, "summary", **self.period()).data
        self.assertEqual((summary["jp_scheduled"], summary["jp_recorded"]), (3, 2))


class LetterTests(MonitoringData):
    def letters_url(self, *args, name="list"):
        return reverse(f"monitoring-letter-{name}", args=args)

    def draft(self, user=None):
        self.client.force_authenticate(user or self.headmaster)
        return self.client.get(self.letters_url(name="draft"), {"teacher": self.teacher.id, **self.period()})

    def issue(self, **extra):
        draft = self.draft().data
        payload = {
            "teacher": self.teacher.id,
            "level": draft["level"],
            "subject": draft["subject"],
            "body": draft["body"],
            "period_from": draft["period_from"],
            "period_to": draft["period_to"],
            "snapshot": draft["snapshot"],
            **extra,
        }
        return self.client.post(self.letters_url(), payload, format="json")

    def test_only_headmaster_can_draft_and_issue(self):
        waka = make_user("waka", Role.TEACHER)
        LeadershipAccess.objects.create(school=self.school, user=waka, position=Position.CURRICULUM)
        for user in (waka, self.teacher, self.admin):
            with self.subTest(user=user.username):
                self.assertEqual(self.draft(user).status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(self.get(self.headmaster, "access").data["can_issue"])
        self.assertFalse(self.get(waka, "access").data["can_issue"])

    def test_draft_mentions_findings(self):
        response = self.draft()
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["level"], 1)
        self.assertIn("JP terlaksana 0 dari 3 JP", response.data["body"])
        self.assertIn("2 pertemuan belum diisi", response.data["body"])

    def test_issue_numbers_levels_and_snapshot(self):
        response = self.issue()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        year = timezone.localdate().year
        self.assertTrue(response.data["number"].startswith("001/ST/"))
        self.assertTrue(response.data["number"].endswith(f"/{year}"))
        self.assertEqual(response.data["signer_name"], self.headmaster.full_name)
        self.assertEqual(response.data["letterhead"]["school_name"], self.school.name)

        second = self.draft().data
        self.assertEqual(second["level"], 2)  # sudah ada Teguran I
        self.assertIn("tindak lanjut", second["body"])
        self.assertTrue(self.issue(level=2).data["number"].startswith("002/"))

    def test_teacher_reads_own_letter_only(self):
        letter_id = self.issue().data["id"]
        other = make_user("guru2", Role.TEACHER)
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(self.letters_url()).data, [])
        self.assertEqual(self.client.get(self.letters_url(letter_id, name="detail")).status_code, 404)

        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get(self.letters_url(name="unread-count")).data["count"], 1)
        self.assertEqual(len(self.client.get(self.letters_url()).data), 1)
        response = self.client.post(self.letters_url(letter_id, name="read"))
        self.assertIsNotNone(response.data["read_at"])
        self.assertEqual(self.client.get(self.letters_url(name="unread-count")).data["count"], 0)
        # Guru tidak bisa membatalkan atau menerbitkan.
        self.assertEqual(
            self.client.post(self.letters_url(letter_id, name="cancel"), {"reason": "x"}).status_code, 403
        )

    def test_cancel_needs_reason_and_letter_is_read_only(self):
        letter_id = self.issue().data["id"]
        self.client.force_authenticate(self.headmaster)
        url = self.letters_url(letter_id, name="cancel")
        self.assertEqual(self.client.post(url, {"reason": ""}).status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.post(url, {"reason": "Salah guru"})
        self.assertEqual(response.data["status"], "cancelled")
        detail = self.letters_url(letter_id, name="detail")
        self.assertEqual(self.client.patch(detail, {"body": "ubah"}).status_code, 405)
        self.assertEqual(self.client.delete(detail).status_code, 405)
        # Surat batal tidak dihitung untuk tingkat teguran berikutnya.
        self.assertEqual(self.draft().data["level"], 1)

    def test_feature_off_hides_letters(self):
        self.issue()
        settings_services.set_feature(self.school, "monitoring", False, None)
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get(self.letters_url()).status_code, status.HTTP_403_FORBIDDEN)

    def test_whatsapp_mark(self):
        letter_id = self.issue().data["id"]
        response = self.client.post(self.letters_url(letter_id, name="whatsapp"))
        self.assertIsNotNone(response.data["whatsapp_sent_at"])


class ContactAndLetterheadTests(MonitoringData):
    def test_normalize_and_format_helpers(self):
        self.assertEqual(normalize_whatsapp("0812-3456-7890"), "6281234567890")
        self.assertEqual(normalize_whatsapp("+62 812 3456 7890"), "6281234567890")
        self.assertEqual(normalize_whatsapp(""), "")
        day = timezone.localdate().replace(month=11, day=1)
        self.assertEqual(
            format_number("{no}/ST/{kode}/{bulan}/{tahun}", 7, day, "smknj"), f"007/ST/SMKNJ/XI/{day.year}"
        )

    def test_contact_permissions(self):
        url = reverse("monitoring-contact", args=[self.teacher.id])
        self.client.force_authenticate(self.teacher)  # pemilik
        self.assertEqual(self.client.put(url, {"whatsapp": "081234567890"}).data["whatsapp"], "6281234567890")
        self.assertEqual(self.client.put(url, {"whatsapp": "12"}).status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(self.headmaster)
        self.assertEqual(self.client.get(url).data["whatsapp"], "6281234567890")
        self.client.force_authenticate(make_user("guru3", Role.TEACHER))
        self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(TeacherContact.objects.count(), 1)

    def test_letterhead_admin_only(self):
        url = reverse("monitoring-letterhead")
        data = {"address": "Jl. Pesantren 1", "city": "Probolinggo", "number_format": "{no}/SMK/{tahun}"}
        self.client.force_authenticate(self.headmaster)
        self.assertEqual(self.client.put(url, data).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.admin)
        response = self.client.put(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["preview"]["city"], "Probolinggo")
        self.assertTrue(response.data["next_number"].startswith("001/SMK/"))
        bad = self.client.put(url, {**data, "number_format": "ST/{tahun}"})
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(WarningLetter.objects.exists())
        self.assertIsNotNone(timedelta)
