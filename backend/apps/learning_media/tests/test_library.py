"""Super Admin mengambil media sekolah ke Pustaka lalu membagikannya."""

import shutil
import tempfile
from io import BytesIO
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from apps.accounts.models import Role
from apps.schools.models import Level, School

from ..models import InteractiveMedia, InteractiveMediaAsset
from .samples import media
from .test_api import MediaTestCase, member

TEMP_MEDIA = tempfile.mkdtemp()


def tearDownModule():
    shutil.rmtree(TEMP_MEDIA, ignore_errors=True)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class TakeFromSchoolTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.foundation = member("yayasan", Role.FOUNDATION, None)
        self.target = School.objects.create(code="smkit", name="SMK Tujuan", level=Level.SMK)
        self.target_teacher = member("guru3", Role.TEACHER, self.target)
        buffer = BytesIO()
        Image.new("RGB", (40, 30), "red").save(buffer, "PNG")
        self.client.force_authenticate(self.teacher)
        asset = self.client.post(
            reverse("learning-media-assets", args=[self.media.id]),
            {"file": SimpleUploadedFile("a.png", buffer.getvalue(), content_type="image/png")},
        ).data
        self.asset = InteractiveMediaAsset.objects.get(pk=asset["id"])
        draft = media()
        draft["parts"][0]["stations"][0]["steps"][1]["image"] = self.asset.ref
        self.media.draft = draft
        self.media.save()

    def take(self, *items, schools=(), user=None):
        self.client.force_authenticate(user or self.foundation)
        return self.client.post(
            reverse("learning-media-from-school"),
            {
                "school": self.school.id,
                "media": [item.id for item in items],
                "schools": [school.id for school in schools],
            },
            format="json",
        )

    def files(self):
        return {path for path in Path(TEMP_MEDIA).rglob("*") if path.is_file()}

    def test_take_share_and_copy_with_images(self):
        self.publish()
        before = InteractiveMedia.objects.get(pk=self.media.id)
        response = self.take(self.media, schools=[self.target])
        self.assertEqual(response.status_code, 201, response.data)
        taken = InteractiveMedia.objects.get(pk=response.data["created"][0])
        self.assertIsNone(taken.school)
        self.assertEqual(taken.title, self.media.title)
        self.assertEqual(taken.origin_label, f"{self.teacher.full_name} · {self.school.name}")
        new_asset = taken.assets.get()
        self.assertNotEqual(new_asset.file.name, self.asset.file.name)
        source = taken.latest_version().source
        self.assertEqual(source["parts"][0]["stations"][0]["steps"][1]["image"], new_asset.ref)
        # Media asli tidak berubah.
        after = InteractiveMedia.objects.get(pk=self.media.id)
        self.assertEqual((after.draft, after.updated_at), (before.draft, before.updated_at))
        self.assertEqual(after.versions.count(), 1)

        self.client.force_authenticate(self.target_teacher)
        rows = self.client.get(reverse("learning-media-list"), {"library": 1}).data["results"]
        self.assertEqual([row["id"] for row in rows], [taken.id])
        copy = self.client.post(reverse("learning-media-copy", args=[taken.id]))
        self.assertEqual(copy.status_code, 201, copy.data)
        copied = InteractiveMedia.objects.get(pk=copy.data["id"])
        self.assertEqual((copied.school, copied.assets.count()), (self.target, 1))
        self.assertEqual(self.publish(copied, self.target_teacher).status_code, 201)

    def test_list_only_published_and_marks_taken(self):
        self.client.force_authenticate(self.foundation)
        url = reverse("learning-media-school-media")
        self.assertEqual(self.client.get(url, {"school": self.school.id}).data, [])
        self.publish()
        self.client.force_authenticate(self.foundation)
        row = self.client.get(url, {"school": self.school.id}).data[0]
        self.assertEqual((row["id"], row["version"], row["in_library"]), (self.media.id, 1, False))
        self.assertEqual(self.take(self.media).status_code, 201)
        self.assertTrue(self.client.get(url, {"school": self.school.id}).data[0]["in_library"])
        # Tidak diambil dua kali.
        self.assertEqual(self.take(self.media).status_code, 400)
        self.assertEqual(InteractiveMedia.objects.filter(school=None).count(), 1)

    def test_draft_and_foreign_media_rejected(self):
        self.assertEqual(self.take(self.media).status_code, 400)  # belum terbit
        self.publish()
        self.client.force_authenticate(self.foundation)
        response = self.client.post(
            reverse("learning-media-from-school"),
            {"school": self.target.id, "media": [self.media.id]},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_all_or_nothing_removes_copied_files(self):
        self.publish()
        broken = InteractiveMedia.objects.create(
            school=self.school, title="Z rusak", draft=self.media.draft, created_by=self.teacher
        )
        version = self.media.latest_version()
        version.pk, version.media = None, broken
        version.save()  # merujuk gambar yang bukan miliknya
        before = self.files()
        self.assertEqual(self.take(self.media, broken).status_code, 400)
        self.assertFalse(InteractiveMedia.objects.filter(school=None).exists())
        self.assertEqual(self.files(), before)

    def test_only_super_admin(self):
        self.publish()
        for user in (self.teacher, self.admin, self.student):
            self.assertEqual(self.take(self.media, user=user).status_code, 403)
            url = reverse("learning-media-school-media")
            self.assertEqual(self.client.get(url, {"school": self.school.id}).status_code, 403)
