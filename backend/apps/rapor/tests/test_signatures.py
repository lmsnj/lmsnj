"""Tanda tangan & stempel digital (RPT-K01..K03)."""

import io
import shutil
import tempfile
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APITestCase

from apps.accounts.models import Role

from .. import services
from ..models import (
    ClassMember,
    DocumentIssue,
    ReportGrade,
    ReportState,
    ReportStatus,
    SchoolProfile,
    Signatory,
    SignatureImage,
    Student,
)
from .helpers import RaporFixture, make_user

TEMP_MEDIA = tempfile.mkdtemp()


def scan(name="ttd.png", size=(400, 200)):
    """Gambar "pindaian": latar putih + coretan hitam di tengah."""
    image = Image.new("RGB", size, "white")
    for x in range(100, 300):
        for y in range(90, 110):
            image.putpixel((x, y), (10, 10, 10))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return SimpleUploadedFile(name, out.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class SignatureTests(RaporFixture, APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.mtk = self.make_curriculum("MTK", "Matematika", teacher=self.guru)
        self.ani = Student.objects.create(school=self.school, full_name="Ani", nis="1", nisn="0000000001")
        ClassMember.objects.create(school=self.school, class_group=self.group, student=self.ani, number=1)
        ReportGrade.objects.create(school=self.school, student=self.ani, curriculum=self.mtk, term=self.term,
                                   class_group=self.group, score=80)  # fmt: skip
        SchoolProfile.objects.create(school=self.school, name="SMK Contoh", signing_city="Kota")
        self.term.report_date = date(2026, 7, 8)
        self.term.save()
        Signatory.objects.create(school=self.school, position="Kepala Sekolah", name="Dr. Kepsek, M.Pd.",
                                 starts_on=date(2025, 1, 1))  # fmt: skip

    def upload(self, user, kind="signature", name="Dr. Kepsek, M.Pd.", file=None, **extra):
        self.client.force_authenticate(user)
        return self.client.post(reverse("rpt-signature-images"),
                                {"kind": kind, "name": name, "image": file or scan(), **extra},
                                format="multipart")  # fmt: skip

    def report(self, user, **params):
        self.client.force_authenticate(user)
        return self.client.get(reverse("rpt-report-print"),
                               {"class_group": self.group.id, "term": self.term.id, **params}).data  # fmt: skip

    def test_only_admin_uploads(self):
        self.assertEqual(self.upload(self.guru).status_code, 403)
        res = self.upload(self.admin)
        self.assertEqual(res.status_code, 201, res.data)
        self.client.force_authenticate(self.guru)
        self.assertEqual(self.client.get(reverse("rpt-signature-images")).status_code, 200)  # baca: staf

    def test_background_removed_and_trimmed(self):
        self.upload(self.admin)
        item = SignatureImage.objects.get()
        with item.image.open("rb") as file:
            image = Image.open(file)
            image.load()
        self.assertEqual(image.mode, "RGBA")
        self.assertEqual(image.size, (200, 20))  # tepi putih dipotong
        self.assertEqual(image.getpixel((0, 0))[3], 255)

    def test_rejects_non_image_and_requires_name(self):
        fake = SimpleUploadedFile("ttd.png", b"bukan gambar", content_type="image/png")
        self.assertEqual(self.upload(self.admin, file=fake).status_code, 400)
        self.assertEqual(self.upload(self.admin, name="  ").status_code, 400)
        svg = SimpleUploadedFile("ttd.svg", b"<svg/>", content_type="image/svg+xml")
        self.assertEqual(self.upload(self.admin, file=svg).status_code, 400)

    def test_reupload_replaces_and_deletes_old_file(self):
        self.upload(self.admin)
        old = SignatureImage.objects.get().image.name
        res = self.upload(self.admin, name="dr. kepsek,  m.pd.")  # nama sama (huruf/spasi diabaikan)
        self.assertEqual(res.status_code, 200)
        item = SignatureImage.objects.get()
        self.assertNotEqual(item.image.name, old)
        self.assertFalse(item.image.storage.exists(old))
        self.client.delete(reverse("rpt-signature-image", args=[item.id]))
        self.assertFalse(item.image.storage.exists(item.image.name))

    def test_printed_on_official_only_and_codes_unchanged(self):
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                    state=ReportState.FINAL)  # fmt: skip
        before = self.report(self.wali)["students"][0]["verification"]["code"]
        self.upload(self.admin)
        self.upload(self.admin, kind="stamp", name="")
        data = self.report(self.wali)
        self.assertTrue(data["headmaster"]["signature"].startswith("data:image/png;base64,"))
        self.assertTrue(data["stamp"].startswith("data:image/png;base64,"))
        self.assertNotIn("signature", data["homeroom"])  # wali kelas belum punya gambar
        self.assertEqual(data["students"][0]["verification"]["code"], before)  # sidik dokumen tidak berubah
        self.assertEqual(DocumentIssue.objects.count(), 1)
        pure = self.report(self.wali, versi="murni")
        self.assertNotIn("signature", pure["headmaster"])
        self.assertNotIn("stamp", pure)

    def test_student_copy_has_no_signature_or_stamp(self):
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term,
                                    state=ReportState.FINAL, released_at=timezone.now())  # fmt: skip
        self.upload(self.admin)
        self.upload(self.admin, kind="stamp", name="")
        school_code = self.report(self.wali)["students"][0]["verification"]["code"]
        student = Student.objects.get()
        student.user = make_user("siswa9", Role.STUDENT)
        student.save()
        self.client.force_authenticate(student.user)
        res = self.client.get(
            reverse("rpt-my-report-print"), {"class_group": self.group.id, "term": self.term.id}
        )
        self.assertTrue(res.data["copy"])
        self.assertNotIn("data:image", str(res.data))
        self.assertEqual(res.data["headmaster"]["name"], "Dr. Kepsek, M.Pd.")
        self.assertEqual(res.data["students"][0]["verification"]["code"], school_code)

    def test_inactive_not_printed(self):
        self.upload(self.admin)
        item = SignatureImage.objects.get()
        self.client.patch(reverse("rpt-signature-image", args=[item.id]), {"is_active": False}, format="json")
        self.assertNotIn("signature", self.report(self.wali)["headmaster"])

    def test_suggested_names(self):
        self.client.force_authenticate(self.admin)
        names = [n["name"] for n in self.client.get(reverse("rpt-signature-images")).data["names"]]
        self.assertEqual(names, ["Dr. Kepsek, M.Pd.", "Wali1"])

    def test_image_file_view(self):
        self.upload(self.admin)
        item = SignatureImage.objects.get()
        res = self.client.get(reverse("rpt-signature-image-file", args=[item.id]))
        self.assertEqual(res["Content-Type"], "image/png")
