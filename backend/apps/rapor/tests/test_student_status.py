"""Status siswa: mutasi keluar / keluar tidak dimuat di semester sejak ia keluar (RPT-B04)."""

from datetime import date

from django.urls import reverse
from rest_framework.test import APITestCase

from .. import grades
from ..models import AcademicTerm, ClassMember, Student, StudentStatus
from .helpers import RaporFixture


class StudentStatusTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()  # X-RPL 2025/2026, semester Genap (Jan-Jun 2026) aktif
        self.odd = AcademicTerm.objects.create(
            school=self.school, academic_year=self.group.academic_year, semester=1
        )
        self.ani = self.member("Ani", 1)
        self.budi = self.member("Budi", 2)
        self.client.force_authenticate(self.admin)

    def member(self, name, number, **extra):
        student = Student.objects.create(school=self.school, full_name=name, **extra)
        ClassMember.objects.create(school=self.school, class_group=self.group, student=student, number=number)
        return student

    def names(self, term=None, **kwargs):
        return [m.student.full_name for m in grades.members_of(self.group, term, **kwargs)]

    def leave(self, student, status=StudentStatus.TRANSFER_OUT, left_date=None):
        student.status, student.left_date = status, left_date
        student.save()

    def test_left_during_even_term_kept_in_odd_term(self):
        self.leave(self.budi, left_date=date(2026, 3, 2))
        self.assertEqual(self.names(self.term), ["Ani"])
        self.assertEqual(self.names(self.odd), ["Ani", "Budi"])
        self.assertEqual(self.names(), ["Ani", "Budi"])  # tanpa semester (buku induk) = semua

    def test_left_after_term_still_listed(self):
        self.leave(self.budi, status=StudentStatus.DROPPED, left_date=date(2026, 7, 1))
        self.assertEqual(self.names(self.term), ["Ani", "Budi"])
        self.assertEqual(self.names(whole_year=True), ["Ani", "Budi"])

    def test_without_date_hidden_from_current_term_only(self):
        # tanggal kosong = hari ini: semester yang sudah lewat tetap memuatnya
        self.leave(self.budi)
        current = AcademicTerm.objects.create(school=self.school, academic_year="2026/2027", semester=1)
        self.assertEqual(self.names(current), ["Ani"])
        self.assertEqual(self.names(self.term), ["Ani", "Budi"])

    def test_graduated_and_transfer_in_stay(self):
        self.leave(self.budi, status=StudentStatus.GRADUATED, left_date=date(2026, 1, 5))
        self.leave(self.ani, status=StudentStatus.TRANSFER_IN, left_date=date(2026, 1, 5))
        self.assertEqual(self.names(self.term), ["Ani", "Budi"])

    def test_grade_sheet_and_save_skip_left_student(self):
        self.leave(self.budi, left_date=date(2026, 2, 1))
        res = self.client.get(reverse("rpt-grades"), {"class_group": self.group.pk})
        self.assertEqual([s["full_name"] for s in res.data["students"]], ["Ani"])
        curriculum = self.make_curriculum("MTK", "Matematika")
        res = self.client.put(reverse("rpt-grades"), {"class_group": self.group.pk, "records": [
            {"student": self.budi.pk, "curriculum": curriculum.pk, "score": 80}]}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 400)

    def test_promotion_skips_student_who_left_this_year(self):
        self.leave(self.budi, left_date=date(2025, 11, 1))
        res = self.client.get(reverse("rpt-promotion"), {"class_group": self.group.pk})
        self.assertEqual([s["full_name"] for s in res.data["students"]], ["Ani"])

    def test_api_saves_left_fields_and_clears_them_when_active(self):
        url = reverse("rpt-student-detail", args=[self.budi.pk])
        res = self.client.patch(url, {"status": "mutasi_keluar", "left_date": "2026-03-02",
                                      "left_note": "Pindah ke SMK Lain"}, format="json")  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["left_date"], res.data["left_note"]), ("2026-03-02", "Pindah ke SMK Lain"))
        res = self.client.patch(url, {"status": "aktif"}, format="json")
        self.assertEqual((res.data["left_date"], res.data["left_note"]), (None, ""))
