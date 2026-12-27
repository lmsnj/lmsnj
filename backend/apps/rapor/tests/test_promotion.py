"""Kenaikan kelas & alumni (Tahap 3 langkah 3c: RPT-D05, H07..H09) + Hasil Belajar."""

from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import Role

from .. import promotions, services
from ..models import (
    AcademicTerm,
    ClassGroup,
    ClassMember,
    Extracurricular,
    Graduation,
    Promotion,
    ReportGrade,
    SchoolProfile,
    SemesterRecord,
    Student,
    StudentExtra,
    StudentStatus,
)
from .helpers import RaporFixture, make_user

NEXT = "2026/2027"


class PromotionTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()  # X-RPL 2025/2026, semester Genap aktif
        services.create_starters(self.school)  # Perlu Bimbingan 0-49 = predikat terendah
        SchoolProfile.objects.create(school=self.school, name="SMK Contoh", promotion_max_low_subjects=1,
                                     promotion_max_absent=3)  # fmt: skip
        self.odd = AcademicTerm.objects.create(
            school=self.school, academic_year=self.group.academic_year, semester=1
        )
        self.xi = self.next_group("XI-RPL", "XI")
        self.x_next = self.next_group("X-RPL", "X")
        self.siswa_user = make_user("budi", Role.STUDENT)
        self.ani = self.member("Ani", 1)
        self.budi = self.member("Budi", 2, user=self.siswa_user)
        self.cici = self.member("Cici", 3)
        subjects = [
            self.make_curriculum("MTK", "Matematika"),
            self.make_curriculum("BIN", "Bahasa Indonesia"),
        ]
        for student, scores in ((self.ani, (90, 80)), (self.budi, (40, 45)), (self.cici, (85, 30))):
            for curriculum, score in zip(subjects, scores):
                ReportGrade.objects.create(school=self.school, student=student, curriculum=curriculum, term=self.term,
                                           class_group=self.group, score=score)  # fmt: skip
        for term, days in ((self.odd, 3), (self.term, 2)):
            SemesterRecord.objects.create(school=self.school, student=self.cici, term=term, class_group=self.group,
                                          absent=days)  # fmt: skip
        self.client.force_authenticate(self.admin)

    def next_group(self, name, grade):
        return ClassGroup.objects.create(school=self.school, academic_year=NEXT, name=name, grade=grade,
                                         program=self.program)  # fmt: skip

    def member(self, name, number, user=None):
        student = Student.objects.create(school=self.school, full_name=name, user=user)
        ClassMember.objects.create(school=self.school, class_group=self.group, student=student, number=number)
        return student

    def sheet(self, user=None):
        self.client.force_authenticate(user or self.admin)
        res = self.client.get(reverse("rpt-promotion"), {"class_group": self.group.pk})
        self.assertEqual(res.status_code, 200, res.data)
        return res.data, {s["full_name"]: s for s in res.data["students"]}

    def put(self, records, user=None):
        self.client.force_authenticate(user or self.admin)
        return self.client.put(reverse("rpt-promotion"), {"class_group": self.group.pk, "records": records},
                               format="json")  # fmt: skip

    def test_suggestions_from_criteria(self):
        data, rows = self.sheet()
        self.assertEqual((data["next_year"], data["lowest_predicate"]), (NEXT, "Perlu Bimbingan"))
        self.assertEqual((rows["Ani"]["suggestion"], rows["Ani"]["suggested_target"]), ("naik", self.xi.id))
        self.assertEqual(rows["Budi"]["suggestion"], "ditinjau")
        self.assertIn("2 mapel berpredikat terendah (maks. 1)", rows["Budi"]["reasons"])
        self.assertEqual((rows["Cici"]["low_subjects"], rows["Cici"]["absent"]), (1, 5))
        self.assertEqual(rows["Cici"]["reasons"], ["5 hari tanpa keterangan (maks. 3)"])
        # kriteria kosong = tidak dipakai
        SchoolProfile.objects.filter(school=self.school).update(promotion_max_low_subjects=None,
                                                                promotion_max_absent=None)  # fmt: skip
        _, rows = self.sheet()
        self.assertEqual({r["suggestion"] for r in rows.values()}, {"naik"})

    def test_decisions_suggest_and_process(self):
        res = self.client.post(
            reverse("rpt-promotion-suggest"), {"class_group": self.group.pk}, format="json"
        )
        self.assertEqual(res.data, {"changed": 1})  # hanya Ani yang memenuhi kriteria
        self.assertEqual(Promotion.objects.get(student=self.ani).target_group, self.xi)
        # wali kelas memutuskan hasil rapat; tujuan bawaan Tidak Naik = tingkat sama tahun berikutnya
        res = self.put(
            [{"student": self.budi.pk, "status": "tidak_naik", "note": "Rapat 20 Juni"}], self.wali
        )
        self.assertEqual(res.status_code, 200, res.data)
        _, rows = self.sheet()
        self.assertEqual(rows["Budi"]["suggested_target"], self.x_next.id)
        # rombel tujuan harus di tahun ajaran berikutnya
        self.assertEqual(
            self.put([{"student": self.cici.pk, "target_group": self.group.pk}]).status_code, 400
        )
        url = reverse("rpt-promotion-process")
        res = self.client.post(url, {"class_group": self.group.pk}, format="json")
        self.assertEqual(res.data["added"], 2)
        self.assertFalse(ClassMember.objects.filter(class_group__academic_year=NEXT).exists())  # pratinjau
        res = self.client.post(url, {"class_group": self.group.pk, "dry_run": False}, format="json")
        results = {r["full_name"]: r["result"] for r in res.data["rows"]}
        self.assertEqual(results, {"Ani": "masuk XI-RPL", "Budi": "masuk X-RPL", "Cici": "belum diputuskan"})
        self.assertTrue(ClassMember.objects.filter(class_group=self.x_next, student=self.budi).exists())
        self.assertEqual(Promotion.objects.get(student=self.budi).target_group, self.x_next)
        res = self.client.post(url, {"class_group": self.group.pk}, format="json")
        self.assertEqual(res.data["added"], 0)
        self.assertEqual(res.data["rows"][0]["result"], "sudah di XI-RPL")

    def test_permissions(self):
        self.sheet(self.wali)
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(
            self.client.get(reverse("rpt-promotion"), {"class_group": self.group.pk}).status_code, 403
        )
        self.client.force_authenticate(self.wali)
        res = self.client.post(
            reverse("rpt-promotion-process"), {"class_group": self.group.pk}, format="json"
        )
        self.assertEqual(res.status_code, 403)
        self.assertEqual(
            self.client.get(reverse("rpt-promotion-hold-back"), {"year": "2025/2026"}).status_code, 403
        )
        # rombel tingkat akhir memakai Kelulusan
        self.group.grade = "XII"
        self.group.save()
        self.client.force_authenticate(self.admin)
        data, _ = self.sheet()
        self.assertTrue(data["final_grade"])
        self.assertFalse(data["can_edit"])
        self.assertEqual(self.put([{"student": self.ani.pk, "status": "naik"}]).status_code, 400)

    def test_hold_back_list_and_alumni(self):
        self.put(
            [
                {"student": self.budi.pk, "status": "tidak_naik"},
                {"student": self.cici.pk, "status": "tidak_naik"},
            ]
        )
        res = self.client.get(reverse("rpt-promotion-hold-back"), {"year": "2025/2026"})
        self.assertEqual(
            res.data, {"user_ids": [self.siswa_user.id], "names": ["Budi"], "unlinked": ["Cici"]}
        )
        xii = ClassGroup.objects.create(school=self.school, academic_year=NEXT, name="XII-RPL", grade="XII",
                                        program=self.program)  # fmt: skip
        for student, status in ((self.ani, "lulus"), (self.cici, "tidak_lulus")):
            ClassMember.objects.create(school=self.school, class_group=xii, student=student)
            Graduation.objects.create(school=self.school, student=student, class_group=xii, status=status)
        res = self.client.post(reverse("rpt-graduation-alumni"), {"class_group": xii.pk}, format="json")
        self.assertEqual(res.data, {"changed": 1, "passed": 1})
        self.ani.refresh_from_db()
        self.cici.refresh_from_db()
        self.assertEqual((self.ani.status, self.cici.status), (StudentStatus.GRADUATED, StudentStatus.ACTIVE))
        # alumni tetap bisa dicari di buku induk
        res = self.client.get(reverse("rpt-student-list"), {"status": "lulus"})
        self.assertEqual([s["full_name"] for s in res.data["results"]], ["Ani"])

    def test_hasil_belajar_print(self):
        self.ani.entry_year = 2025
        self.ani.save()
        self.put([{"student": self.ani.pk, "status": "naik"}])
        extra = Extracurricular.objects.create(school=self.school, name="Pramuka")
        StudentExtra.objects.create(school=self.school, student=self.ani, term=self.term, extracurricular=extra,
                                    score=88)  # fmt: skip
        res = self.client.get(reverse("rpt-graduation-print"),
                              {"class_group": self.group.pk, "kind": "hasil-belajar", "student": self.ani.pk})  # fmt: skip
        self.assertEqual(res.status_code, 200, res.data)
        ani = res.data["students"][0]
        self.assertEqual(ani["decisions"], [{"kind": "naik", "status": "yes"}, {"kind": "naik", "status": ""},
                                            {"kind": "lulus", "status": ""}])  # fmt: skip
        self.assertEqual(ani["extras"], [{"name": "Pramuka", "scores": {"2": 88}}])
        self.assertFalse(ani["draft"])

    def test_profile_criteria_and_default_target(self):
        res = self.client.patch(reverse("rpt-profile"), {"promotion_max_absent": 10}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(promotions.criteria_of(self.school)["max_absent"], 10)
        self.assertIsNone(promotions.default_target(self.group, "ditinjau", [self.xi]))
