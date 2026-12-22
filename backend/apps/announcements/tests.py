from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school

from .models import Announcement, AnnouncementRead


def make_user(username, role, **extra):
    user = User.objects.create_user(
        username=username, password="x", full_name=username.title(), role=role, **extra
    )
    user.schools.add(default_school())
    return user


class AnnouncementTests(APITestCase):
    url = reverse("announcement-list")

    def setUp(self):
        self.admin = make_user("admin1", Role.ADMIN)
        self.teacher = make_user("guru1", Role.TEACHER)
        self.other_teacher = make_user("guru2", Role.TEACHER)
        rpl = Classroom.objects.create(
            school=default_school(), name="XI RPL 1", grade="XI", major="RPL", academic_year="2026/2027"
        )
        tkj = Classroom.objects.create(
            school=default_school(), name="XI TKJ 1", grade="XI", major="TKJ", academic_year="2026/2027"
        )
        web = Subject.objects.create(school=default_school(), code="PWEB", name="Pemrograman Web")
        self.assignment = TeachingAssignment.objects.create(teacher=self.teacher, subject=web, classroom=rpl)
        self.other = TeachingAssignment.objects.create(teacher=self.other_teacher, subject=web, classroom=tkj)
        self.student = make_user("siswa1", Role.STUDENT, classroom=rpl)
        self.student_tkj = make_user("siswa2", Role.STUDENT, classroom=tkj)

    def post(self, user, **data):
        self.client.force_authenticate(user)
        return self.client.post(self.url, {"title": "Info", "body": "Isi", **data}, format="json")

    def titles(self, user):
        self.client.force_authenticate(user)
        return sorted(a["title"] for a in self.client.get(self.url).data["results"])

    def test_admin_posts_school_wide_visible_to_everyone(self):
        res = self.post(self.admin, title="Libur")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(res.data["target_label"], "Seluruh sekolah")
        for user in (self.teacher, self.student, self.student_tkj):
            self.assertEqual(self.titles(user), ["Libur"])

    def test_teacher_posts_to_own_class_only(self):
        self.assertIn("teaching_assignment", self.post(self.teacher).data)  # wajib pilih kelas
        self.assertIn("teaching_assignment", self.post(self.teacher, teaching_assignment=self.other.id).data)
        res = self.post(self.teacher, title="Kelas RPL", teaching_assignment=self.assignment.id)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(res.data["target_label"], "Pemrograman Web · XI RPL 1")
        self.assertEqual(self.titles(self.student), ["Kelas RPL"])
        self.assertEqual(self.titles(self.student_tkj), [])
        self.assertEqual(self.titles(self.other_teacher), [])

    def test_student_cannot_post(self):
        self.assertEqual(self.post(self.student).status_code, status.HTTP_403_FORBIDDEN)

    def test_only_author_or_admin_can_edit(self):
        announcement = Announcement.objects.create(
            school=default_school(),
            title="A",
            body="B",
            teaching_assignment=self.assignment,
            author=self.teacher,
        )
        detail = reverse("announcement-detail", args=[announcement.id])
        self.client.force_authenticate(self.student)
        self.assertFalse(self.client.get(detail).data["can_edit"])
        self.assertEqual(self.client.patch(detail, {"title": "X"}).status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.patch(detail, {"is_pinned": True}).status_code, status.HTTP_200_OK)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(detail).status_code, status.HTTP_204_NO_CONTENT)

    def test_pinned_first_and_filter(self):
        Announcement.objects.create(
            school=default_school(), title="Lama disematkan", body="-", is_pinned=True, author=self.admin
        )
        Announcement.objects.create(school=default_school(), title="Baru", body="-", author=self.admin)
        Announcement.objects.create(
            school=default_school(),
            title="Kelas",
            body="-",
            teaching_assignment=self.assignment,
            author=self.teacher,
        )
        self.client.force_authenticate(self.student)
        titles = [a["title"] for a in self.client.get(self.url).data["results"]]
        self.assertEqual(titles[0], "Lama disematkan")
        res = self.client.get(self.url, {"teaching_assignment": "school"})
        self.assertEqual({a["title"] for a in res.data["results"]}, {"Lama disematkan", "Baru"})
        res = self.client.get(self.url, {"teaching_assignment": self.assignment.id})
        self.assertEqual([a["title"] for a in res.data["results"]], ["Kelas"])

    def popups(self, user):
        self.client.force_authenticate(user)
        res = self.client.get(reverse("announcement-popups"))
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        return [a["title"] for a in res.data]

    def acknowledge(self, user, announcement_id, **auth):
        self.client.force_authenticate(user, **auth)
        return self.client.post(reverse("announcement-acknowledge", args=[announcement_id]))

    def test_popup_shows_until_acknowledged(self):
        first = self.post(self.admin, title="Pertama").data
        self.post(self.teacher, title="Kelas RPL", teaching_assignment=self.assignment.id)
        self.assertEqual(self.popups(self.student), ["Pertama", "Kelas RPL"])
        self.assertEqual(self.popups(self.student_tkj), ["Pertama"])
        for _ in range(2):  # ditekan dua kali tetap satu catatan
            self.assertEqual(self.acknowledge(self.student, first["id"]).status_code, 204)
        self.assertEqual(self.popups(self.student), ["Kelas RPL"])
        self.assertEqual(self.popups(self.student_tkj), ["Pertama"])
        # Jumlah pembaca hanya untuk admin/penulis; pengumumannya sendiri tetap bisa dibaca siswa.
        detail = reverse("announcement-detail", args=[first["id"]])
        self.assertIsNone(self.client.get(detail).data["read_count"])
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(detail).data["read_count"], 1)

    def test_popup_off_or_expired_is_hidden(self):
        today = timezone.localdate()
        self.post(self.admin, title="Mati", show_popup=False)
        self.post(self.admin, title="Hari terakhir", popup_until=str(today))
        expired = Announcement.objects.create(
            school=default_school(), title="Lewat", body="-", popup_until=today - timedelta(days=1)
        )
        self.assertEqual(self.popups(self.student), ["Hari terakhir"])
        res = self.post(self.admin, popup_until=str(today - timedelta(days=1)))
        self.assertIn("popup_until", res.data)
        # Pengumuman lama masih bisa diperbaiki tanpa mengganti tanggalnya.
        res = self.client.patch(
            reverse("announcement-detail", args=[expired.id]),
            {"title": "Lewat (revisi)", "popup_until": str(expired.popup_until)},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)

    def test_popup_access(self):
        other = self.post(self.other_teacher, teaching_assignment=self.other.id).data
        self.assertEqual(self.acknowledge(self.student, other["id"]).status_code, 404)
        self.assertEqual(self.acknowledge(self.teacher, other["id"]).status_code, 403)
        self.assertEqual(self.client.get(reverse("announcement-popups")).status_code, 403)

    def test_impersonator_does_not_acknowledge_for_student(self):
        item = self.post(self.admin).data
        res = self.acknowledge(self.student, item["id"], token={"impersonator": self.admin.id})
        self.assertEqual(res.status_code, 204)
        self.assertFalse(AnnouncementRead.objects.exists())
