from datetime import date

from django.urls import reverse
from rest_framework.test import APITestCase

from .. import services
from ..models import (
    ClassMember,
    ReportGrade,
    ReportStatus,
    SchoolProfile,
    SemesterRecord,
    Signatory,
    Student,
)
from .helpers import RaporFixture


class ReportPrintTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.pai = self.make_curriculum("PAI", "Pendidikan Agama", group=self.general, order=1)
        self.bin = self.make_curriculum("BIN", "Bahasa Indonesia", group=self.general, order=2)
        self.pweb = self.make_curriculum("PWEB", "Pemrograman Web", group=self.vocational, order=1)
        self.ani = Student.objects.create(
            school=self.school, full_name="Ani", nis="1/025.1", nisn="0000000001"
        )
        self.budi = Student.objects.create(school=self.school, full_name="Budi", nis="2", nisn="0000000002")
        for number, student in enumerate([self.ani, self.budi], 1):
            ClassMember.objects.create(
                school=self.school, class_group=self.group, student=student, number=number
            )
        ReportGrade.objects.create(school=self.school, student=self.ani, curriculum=self.pweb, term=self.term,
                                   class_group=self.group, score=88, description="Mahir", description_edited=True)  # fmt: skip
        SemesterRecord.objects.create(school=self.school, student=self.ani, term=self.term, class_group=self.group, sick=2,
                                      homeroom_note="Pertahankan.")  # fmt: skip
        SchoolProfile.objects.create(school=self.school, name="SMK Contoh", village="Desa", district="Kec",
                                     regency="Kab", signing_city="Kota")  # fmt: skip
        self.term.report_date = date(2026, 7, 8)
        self.term.save()
        Signatory.objects.create(school=self.school, position="Kepala Sekolah", name="Kepsek", id_label="NIP",
                                 id_number="123", starts_on=date(2025, 1, 1))  # fmt: skip
        self.wali.nip = "999"
        self.wali.save()

    def get(self, user, **params):
        self.client.force_authenticate(user)
        return self.client.get(reverse("rpt-report-print"), {"class_group": self.group.pk, **params})

    def test_document(self):
        res = self.get(self.wali, student=self.ani.pk)
        self.assertEqual(res.status_code, 200, res.data)
        data = res.data
        self.assertFalse(data["final"])
        self.assertEqual(
            (data["school"]["address"], data["place_date"]), ("Desa Kec Kab", "Kota, 8 Juli 2026")
        )
        self.assertEqual(data["semester_number"], 2)
        self.assertEqual(data["homeroom"], {"name": "Wali1", "id_text": "NIP. 999"})
        self.assertEqual(data["headmaster"], {"name": "Kepsek", "id_text": "NIP. 123"})
        [ani] = data["students"]
        self.assertEqual([g["name"] for g in ani["groups"]], ["Umum", "Kejuruan"])
        self.assertEqual(
            [s["name"] for s in ani["groups"][0]["subjects"]], ["Pendidikan Agama", "Bahasa Indonesia"]
        )
        self.assertEqual(ani["groups"][1]["subjects"][0]["score"], 88)
        self.assertEqual((ani["sick"], ani["permit"], ani["absent"]), (2, 0, 0))
        self.assertEqual(ani["homeroom_note"], "Pertahankan.")
        self.assertEqual(len(self.get(self.admin).data["students"]), 2)
        ReportStatus.objects.create(school=self.school, class_group=self.group, term=self.term, state="final")
        self.assertTrue(self.get(self.admin).data["final"])

    def test_access(self):
        self.assertEqual(self.get(self.other_teacher).status_code, 403)

    def test_template(self):
        url = reverse("rpt-print-template")
        self.client.force_authenticate(self.wali)
        self.assertEqual(self.client.get(url).data["paper_size"], "A4")
        body = {"paper_size": "F4", "margins": {"top": 10, "right": 10, "bottom": 10, "left": 15},
                "options": {"teacher_id_label": "NIUP", "title": "LAPORAN HASIL BELAJAR", "note_max_length": 400}}  # fmt: skip
        self.assertEqual(self.client.put(url, body, format="json").status_code, 403)
        self.client.force_authenticate(self.admin)
        res = self.client.put(url, body, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["paper_size"], res.data["options"]["teacher_id_label"]), ("F4", "NIUP"))
        self.assertEqual(self.get(self.admin, student=self.ani.pk).data["homeroom"]["id_text"], "NIUP. 999")
        bad = {**body, "paper_size": "A3", "margins": {"top": 99}}
        self.assertEqual(
            set(self.client.put(url, bad, format="json").data) >= {"paper_size", "margin_top"}, True
        )
