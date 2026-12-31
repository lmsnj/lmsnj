"""Guru memasang media ke beberapa kelas sekaligus (membuat materi yang langsung terlihat siswa)."""

from django.urls import reverse

from apps.academics.models import Classroom, TeachingAssignment
from apps.accounts.models import Role
from apps.materials.models import Material
from apps.schools.models import Level, School

from ..models import InteractiveMedia
from .test_api import MediaTestCase, member


class AttachTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.room2 = self.make_room("X RPL 2")
        self.assignment2 = self.assign(self.teacher, self.room2)
        self.url = reverse("learning-media-attach", args=[self.media.id])

    def make_room(self, name, year="2026/2027"):
        return Classroom.objects.create(
            school=self.school, name=name, grade="X", major="RPL", academic_year=year
        )

    def assign(self, teacher, room):
        return TeachingAssignment.objects.create(teacher=teacher, subject=self.subject, classroom=room)

    def attach(self, *assignments, user=None):
        self.client.force_authenticate(user or self.teacher)
        return self.client.post(
            self.url,
            {"title": "Belajar Algoritma", "teaching_assignments": [a.id for a in assignments]},
            format="json",
        )

    def student_titles(self):
        self.client.force_authenticate(self.student)
        rows = self.client.get(reverse("material-list"), {"material_type": "media"}).data["results"]
        return [row["title"] for row in rows]

    def test_attach_to_many_classes_and_student_sees_it(self):
        self.publish()
        self.assertEqual(self.student_titles(), [])
        response = self.attach(self.assignment, self.assignment2)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([row["state"] for row in response.data], ["published", "published"])
        self.assertEqual(self.student_titles(), ["Belajar Algoritma"])
        # Ditekan dua kali tidak membuat materi kembar.
        self.attach(self.assignment, self.assignment2)
        self.assertEqual(Material.objects.count(), 2)
        self.client.force_authenticate(self.teacher)
        detail = self.client.get(reverse("learning-media-detail", args=[self.media.id])).data
        self.assertEqual(detail["published_material_count"], 2)

    def test_placed_last_and_draft_is_published_instead_of_duplicated(self):
        self.publish()
        Material.objects.create(
            teaching_assignment=self.assignment,
            title="Link",
            material_type="link",
            url="https://a.id",
            order=4,
        )
        self.attach(self.assignment)
        material = Material.objects.get(interactive_media=self.media)
        self.assertEqual((material.order, material.created_by), (5, self.teacher))
        Material.objects.filter(pk=material.pk).update(is_published=False)
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get(self.url).data[0]["state"], "draft")
        self.attach(self.assignment)
        material.refresh_from_db()
        self.assertTrue(material.is_published)
        self.assertEqual(Material.objects.filter(interactive_media=self.media).count(), 1)

    def test_unpublished_media_and_foreign_class_rejected(self):
        self.assertEqual(self.attach(self.assignment).status_code, 400)  # belum terbit
        self.publish()
        other = self.assign(self.other_teacher, self.make_room("X RPL 3"))
        self.assertEqual(self.attach(self.assignment, other).status_code, 400)
        self.assertFalse(Material.objects.exists())

    def test_team_is_one_row_and_old_year_hidden(self):
        self.publish()
        self.assign(self.other_teacher, self.room)
        self.assign(self.teacher, self.make_room("X LAMA", "2025/2026"))
        self.client.force_authenticate(self.teacher)
        rows = self.client.get(self.url).data
        self.assertEqual([r["teaching_assignment"] for r in rows], [self.assignment.id, self.assignment2.id])
        # Rekan setim melihat media yang sudah dipasang, tercatat pada pengampunya sendiri.
        self.attach(self.assignment)
        self.client.force_authenticate(self.other_teacher)
        rows = self.client.get(self.url).data
        self.assertEqual([r["state"] for r in rows], ["published"])
        self.assertNotEqual(rows[0]["teaching_assignment"], self.assignment.id)

    def test_only_teachers_of_the_school(self):
        self.publish()
        self.assertEqual(self.attach(self.assignment, user=self.admin).status_code, 403)
        self.assertEqual(self.attach(self.assignment, user=self.student).status_code, 403)
        other_school = School.objects.create(code="lain", name="Lain", level=Level.SMK)
        outsider = member("guru9", Role.TEACHER, other_school)
        self.assertEqual(self.attach(self.assignment, user=outsider).status_code, 404)
        self.assertTrue(InteractiveMedia.objects.filter(pk=self.media.pk).exists())
