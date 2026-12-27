"""Langkah 3d: pas foto 3x4 (satu per satu & ZIP) dan cetak Buku Induk / Cover."""

import io
import os
import shutil
import tempfile
import zipfile
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image
from rest_framework.test import APITestCase

from apps.accounts.models import Role

from .. import photos
from ..models import ClassMember, PrintTemplate, SchoolProfile, Signatory, Student
from .helpers import RaporFixture, make_user

TEMP_MEDIA = tempfile.mkdtemp()


def image_bytes(size=(800, 600), fmt="JPEG"):
    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buffer, fmt)
    return buffer.getvalue()


def zip_bytes(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    buffer.seek(0)
    return buffer.getvalue()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class PhotoTests(RaporFixture, APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.make_base()
        self.ani = Student.objects.create(school=self.school, full_name="Ani", nis="1", nisn="0012345678")
        self.budi = Student.objects.create(school=self.school, full_name="Budi", nis="2", nisn="0087654321")
        ClassMember.objects.create(school=self.school, class_group=self.group, student=self.ani, number=1)
        ClassMember.objects.create(school=self.school, class_group=self.group, student=self.budi, number=2)

    def url(self, student, name="rpt-student-photo"):
        return reverse(name, args=[student.pk])

    def test_process_crops_to_three_by_four(self):
        for size in ((800, 600), (300, 900)):
            with Image.open(io.BytesIO(photos.process(image_bytes(size)))) as image:
                self.assertEqual((image.format, image.size), ("JPEG", (photos.WIDTH, photos.HEIGHT)))
        with self.assertRaises(ValueError):
            photos.process(b"bukan gambar")

    def assert_photo_opens(self):
        res = self.client.get(self.url(self.ani))
        self.assertEqual(res.status_code, 200)
        res.close()  # Windows menolak menghapus file yang masih terbuka

    def test_upload_view_remove(self):
        self.client.force_authenticate(self.admin)
        res = self.client.post(
            self.url(self.ani),
            {"file": SimpleUploadedFile("a.png", image_bytes(fmt="PNG"))},
            format="multipart",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.ani.refresh_from_db()
        first = self.ani.photo.path
        self.assertTrue(os.path.exists(first))
        # ganti foto: file lama dihapus
        self.client.post(
            self.url(self.ani), {"file": SimpleUploadedFile("b.jpg", image_bytes())}, format="multipart"
        )
        self.ani.refresh_from_db()
        self.assertFalse(os.path.exists(first))
        detail = self.client.get(reverse("rpt-student-detail", args=[self.ani.pk]))
        self.assertTrue(detail.data["has_photo"])
        self.assertNotIn("photo", detail.data)  # path file tidak dikirim
        self.assert_photo_opens()
        # wali kelas boleh melihat, guru lain tidak, guru tidak boleh mengunggah
        self.client.force_authenticate(self.wali)
        self.assert_photo_opens()
        self.assertEqual(
            self.client.post(
                self.url(self.ani), {"file": SimpleUploadedFile("b.jpg", image_bytes())}
            ).status_code,
            403,
        )
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(self.client.get(self.url(self.ani)).status_code, 404)
        self.client.force_authenticate(self.admin)
        second = self.ani.photo.path
        self.assertEqual(self.client.delete(self.url(self.ani)).status_code, 200)
        self.ani.refresh_from_db()
        self.assertFalse(self.ani.photo)
        self.assertFalse(os.path.exists(second))
        self.assertEqual(self.client.get(self.url(self.ani)).status_code, 404)

    def test_upload_rejects_fake_image(self):
        self.client.force_authenticate(self.admin)
        res = self.client.post(
            self.url(self.ani), {"file": SimpleUploadedFile("a.jpg", b"<script>")}, format="multipart"
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("bukan gambar", str(res.data["file"]))

    def test_delete_student_removes_file(self):
        lone = Student.objects.create(school=self.school, full_name="Cici")
        photos.save_photo(lone, image_bytes())
        path = lone.photo.path
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(reverse("rpt-student-detail", args=[lone.pk])).status_code, 204)
        self.assertFalse(os.path.exists(path))

    def test_zip_import(self):
        photos.save_photo(self.budi, image_bytes())
        data = zip_bytes({
            "foto/0012345678.jpg": image_bytes(),
            "87654321.png": image_bytes(fmt="PNG"),  # nol di depan hilang
            "9999999999.jpg": image_bytes(),
            "0012345678.webp": image_bytes(fmt="WEBP"),  # siswa sama dua kali
            "catatan.txt": b"x",
            "__MACOSX/._0012345678.jpg": b"x",
        })  # fmt: skip
        self.client.force_authenticate(self.admin)
        url = reverse("rpt-student-photo-import")
        res = self.client.post(
            url, {"file": SimpleUploadedFile("f.zip", data), "dry_run": "true"}, format="multipart"
        )
        self.assertEqual(res.status_code, 200, res.data)
        status = {row["file"]: row["status"] for row in res.data["rows"]}
        self.assertEqual(
            status,
            {"0012345678.jpg": "ok", "87654321.png": "replace", "9999999999.jpg": "error",
             "0012345678.webp": "error", "catatan.txt": "error"},
        )  # fmt: skip
        self.ani.refresh_from_db()
        self.assertFalse(self.ani.photo)  # simulasi tidak menyimpan
        res = self.client.post(
            url, {"file": SimpleUploadedFile("f.zip", data), "dry_run": "false"}, format="multipart"
        )
        self.assertEqual(res.data["saved"], 2)
        self.ani.refresh_from_db()
        self.assertTrue(self.ani.photo)
        summary = self.client.get(reverse("rpt-student-photo-summary")).data
        self.assertEqual(
            summary["class_groups"], [{"id": self.group.id, "name": "X-RPL", "students": 2, "photos": 2}]
        )
        self.client.force_authenticate(self.wali)
        res = self.client.post(url, {"file": SimpleUploadedFile("f.zip", data)}, format="multipart")
        self.assertEqual(res.status_code, 403)

    def test_zip_rejects_bad_file(self):
        self.client.force_authenticate(self.admin)
        res = self.client.post(
            reverse("rpt-student-photo-import"), {"file": SimpleUploadedFile("f.zip", b"bukan zip")},
            format="multipart",
        )  # fmt: skip
        self.assertEqual(res.status_code, 400)


class BukuIndukPrintTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        self.ani = Student.objects.create(
            school=self.school, full_name="Ani", nis="9924/024.085", nisn="0012345678", gender="P",
            birth_place="Probolinggo", birth_date=date(2010, 5, 2), child_order=2, father_name="Ayah Ani",
            accepted_grade="X", accepted_date=date(2024, 7, 15),
        )  # fmt: skip
        self.budi = Student.objects.create(school=self.school, full_name="Budi")
        ClassMember.objects.create(school=self.school, class_group=self.group, student=self.ani, number=1)
        ClassMember.objects.create(school=self.school, class_group=self.group, student=self.budi, number=2)
        SchoolProfile.objects.create(school=self.school, name="SMK Contoh", signing_city="Kota")
        Signatory.objects.create(school=self.school, position="Kepala Sekolah", name="Kepsek Lama", id_label="NIUP",
                                 id_number="1", starts_on=date(2020, 1, 1), ends_on=date(2025, 6, 30))  # fmt: skip
        Signatory.objects.create(school=self.school, position="Kepala Sekolah", name="Kepsek Baru", id_label="NIUP",
                                 id_number="2", starts_on=date(2025, 7, 1))  # fmt: skip

    def get(self, user, **params):
        self.client.force_authenticate(user)
        return self.client.get(
            reverse("rpt-buku-induk-print"), {"class_group": self.group.pk, "kind": "buku-induk", **params}
        )

    def test_document(self):
        res = self.get(self.wali)
        self.assertEqual(res.status_code, 200, res.data)
        data = res.data
        self.assertTrue(data["final"])
        self.assertEqual(data["texts"]["title"], "BUKU INDUK SISWA SMK Contoh")
        ani, budi = data["students"]
        self.assertEqual(
            (ani["nis"], ani["nisn"], ani["accepted_date"]), ("9924/024.085", "0012345678", "15 Juli 2024")
        )
        self.assertFalse(ani["has_photo"])
        rows = {(r["label"], r["value"]) for s in ani["sections"] for r in s["rows"]}
        self.assertTrue({("Jenis Kelamin", "Perempuan"), ("b. Tanggal", "2 Mei 2010"), ("Anak ke", "2"),
                         ("a. Ayah", "Ayah Ani"), ("Kelahiran", None), ("a. Dikelas", "X")} <= rows)  # fmt: skip
        self.assertEqual([s["title"][:2] for s in ani["sections"]], ["A.", "B.", "C."])
        # penanda tangan = yang menjabat saat siswa diterima; tanpa tanggal = yang menjabat sekarang
        self.assertEqual(
            (ani["place_date"], ani["headmaster"]["name"]), ("Kota, 15 Juli 2024", "Kepsek Lama")
        )
        self.assertEqual(
            (budi["nis"], budi["place_date"], budi["headmaster"]["name"]), ("-", "Kota", "Kepsek Baru")
        )
        self.assertEqual(len(self.get(self.admin, student=self.budi.pk).data["students"]), 1)

    def test_access(self):
        self.assertEqual(self.get(self.other_teacher).status_code, 403)
        kepsek = make_user("kepsek1", Role.TEACHER)
        self.assertEqual(self.get(kepsek).status_code, 403)
        self.assertEqual(self.get(self.admin, kind="lain").status_code, 400)

    def test_cover_uses_school_level_and_template(self):
        self.school.level = "smk"
        self.school.save()
        data = self.get(self.admin, kind="cover").data
        self.assertEqual(data["texts"]["subtitle"], "SEKOLAH MENENGAH KEJURUAN\n( SMK )")
        self.assertEqual(data["students"], [{"id": self.group.id, "full_name": "X-RPL"}])
        PrintTemplate.objects.create(
            school=self.school, document_type="cover_buku_induk", options={"title": "INDUK"}
        )
        self.assertEqual(self.get(self.admin, kind="cover").data["texts"]["title"], "INDUK")


class LmsSignatoryTests(RaporFixture, APITestCase):
    """Kepala Sekolah diambil dari pimpinan LMS (Monitoring > Pimpinan) bila Penanda Tangan tidak diisi."""

    def setUp(self):
        from apps.monitoring.models import LeadershipAccess

        self.make_base()
        self.kepsek = make_user("kepsek1", Role.TEACHER, nip="50700000099")
        LeadershipAccess.objects.create(school=self.school, user=self.kepsek, position="kepala_sekolah")
        PrintTemplate.objects.create(school=self.school, document_type="rapor_semester",
                                     options={"teacher_id_label": "NIUP"})  # fmt: skip
        self.ani = Student.objects.create(
            school=self.school, full_name="Ani", accepted_date=date(2024, 7, 15)
        )
        ClassMember.objects.create(school=self.school, class_group=self.group, student=self.ani, number=1)

    def test_print_and_settings_use_lms_headmaster(self):
        self.client.force_authenticate(self.admin)
        data = self.client.get(
            reverse("rpt-buku-induk-print"), {"class_group": self.group.pk, "kind": "buku-induk"}
        ).data
        self.assertEqual(
            data["students"][0]["headmaster"], {"name": "Kepsek1", "id_text": "NIUP. 50700000099"}
        )
        listed = self.client.get(reverse("rpt-signatory-from-lms")).data
        self.assertEqual([(i["position"], i["name"]) for i in listed], [("Kepala Sekolah", "Kepsek1")])
        active = self.client.get(reverse("rpt-signatory-active"), {"position": "kepala sekolah"}).data
        self.assertTrue(active["from_lms"])
        # Penanda Tangan berperiode yang diisi di Rapor tetap didahulukan (riwayat pejabat lama)
        Signatory.objects.create(school=self.school, position="Kepala Sekolah", name="Kepsek Lama",
                                 starts_on=date(2020, 1, 1), ends_on=date(2025, 6, 30))  # fmt: skip
        data = self.client.get(
            reverse("rpt-buku-induk-print"), {"class_group": self.group.pk, "kind": "buku-induk"}
        ).data
        self.assertEqual(data["students"][0]["headmaster"]["name"], "Kepsek Lama")

    def test_report_without_report_date_still_signed(self):
        # tanggal rapor belum diisi: Kepala Sekolah dari LMS tetap tercetak (tidak bergantung tanggal)
        self.client.force_authenticate(self.admin)
        res = self.client.get(reverse("rpt-report-print"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["headmaster"]["name"], "Kepsek1")
