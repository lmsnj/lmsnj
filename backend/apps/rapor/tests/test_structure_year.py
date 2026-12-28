"""Struktur kurikulum & bank deskripsi per tahun ajaran (RPT-A09): terpisah, terkunci setelah Final, salin tahun lalu."""

from importlib import import_module

from django.apps import apps
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.academics.models import TeachingAssignment

from .. import grades, services
from ..models import (
    AcademicTerm,
    ClassGroup,
    ClassMember,
    Curriculum,
    DescriptionBank,
    Predicate,
    ReportGrade,
    ReportState,
    ReportStatus,
    Student,
)
from .helpers import YEAR, RaporFixture

NEXT = "2026/2027"


class SubjectTeacherTests(RaporFixture, APITestCase):
    """Guru per Mapel (RPT-A10): satu guru untuk mapel yang sama di semua jurusan."""

    def setUp(self):
        self.make_base()
        self.pai = self.make_curriculum("PAI", "Agama")
        self.pjok = self.make_curriculum("PJOK", "Olahraga")
        self.client.force_authenticate(self.admin)

    def test_list_and_assign(self):
        url = reverse("rpt-curriculum-subject-teachers")
        TeachingAssignment.objects.create(
            teacher=self.other_teacher, subject=self.pjok.subject, classroom=self.classroom
        )
        rows = {r["subject_name"]: r for r in self.client.get(url).data["rows"]}
        self.assertEqual((rows["Agama"]["missing"], rows["Olahraga"]["missing"]), (1, 0))
        res = self.client.post(
            url, {"curricula": [self.pai.id, self.pjok.id], "teacher": self.guru.id}, format="json"
        )
        self.assertEqual(res.data["updated"], 2)
        self.pai.refresh_from_db()
        self.assertEqual(self.pai.teacher, self.guru)
        rows = self.client.get(url).data["rows"]
        self.assertEqual([r["missing"] for r in rows], [0, 0])

    def test_rejects_wrong_input_and_ordinary_teacher(self):
        url = reverse("rpt-curriculum-subject-teachers")
        body = {"curricula": [self.pai.id, 99999], "teacher": self.guru.id}
        self.assertEqual(self.client.post(url, body, format="json").status_code, 400)
        body = {"curricula": [self.pai.id], "teacher": self.admin.id}
        self.assertEqual(self.client.post(url, body, format="json").status_code, 400)
        self.client.force_authenticate(self.guru)
        body = {"curricula": [self.pai.id], "teacher": self.guru.id}
        self.assertEqual(self.client.post(url, body, format="json").status_code, 403)
        self.pai.refresh_from_db()
        self.assertIsNone(self.pai.teacher)


class StructureYearTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.good = Predicate.objects.get(school=self.school, name="Baik")
        self.next_term = AcademicTerm.objects.create(school=self.school, academic_year=NEXT, semester=2)
        self.next_group = ClassGroup.objects.create(
            school=self.school, academic_year=NEXT, name="X-RPL", grade="X", program=self.program
        )
        self.pai = self.make_curriculum("PAI", "Agama", teacher=self.guru)
        self.sentence = self.bank(self.pai, "Lama")
        self.bank(None, "Koku lama")
        self.client.force_authenticate(self.admin)

    def bank(self, curriculum, text, year=YEAR):
        return DescriptionBank.objects.create(
            school=self.school, program=self.program, semester_number=2, curriculum=curriculum,
            predicate=self.good, text=text, academic_year=year,
        )  # fmt: skip

    def finalize(self):
        return ReportStatus.objects.create(
            school=self.school, class_group=self.group, term=self.term, state=ReportState.FINAL
        )

    def copy(self, **data):
        return self.client.post(
            reverse("rpt-curriculum-copy-year"), {"from_year": YEAR, "to_year": NEXT, **data}
        )

    def test_copy_then_edit_does_not_touch_last_year(self):
        self.finalize()
        self.assertEqual(self.copy().data, {"curricula": 1, "descriptions": 2, "locked": 0})
        self.assertEqual(self.copy().data, {"curricula": 0, "descriptions": 0, "locked": 0})  # aman diulang
        new = Curriculum.objects.get(academic_year=NEXT)
        self.assertEqual((new.subject, new.teacher), (self.pai.subject, self.guru))
        item = DescriptionBank.objects.get(curriculum=new)
        res = self.client.patch(reverse("rpt-description-detail", args=[item.pk]), {"text": "Baru"})
        self.assertEqual(res.status_code, 200, res.data)
        old, _ = grades.description_lookup(self.group, self.term)
        now, _ = grades.description_lookup(self.next_group, self.next_term)
        self.assertEqual(old, {(self.pai.id, self.good.id): "Lama", (None, self.good.id): "Koku lama"})
        self.assertEqual(now, {(new.id, self.good.id): "Baru", (None, self.good.id): "Koku lama"})
        self.assertEqual(grades.curricula_for(self.group, self.term), [self.pai])
        self.assertEqual(grades.curricula_for(self.next_group, self.next_term), [new])

    def test_copy_skips_inactive_teacher_and_validates_years(self):
        self.guru.is_active = False
        self.guru.save()
        self.copy()
        self.assertIsNone(Curriculum.objects.get(academic_year=NEXT).teacher)
        self.assertEqual(self.copy(to_year=YEAR).status_code, 400)
        self.assertEqual(self.copy(to_year="2040/2041").status_code, 400)
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(self.copy().status_code, 403)

    def test_list_by_year(self):
        url = reverse("rpt-curriculum-list")
        self.assertEqual([c["id"] for c in self.client.get(url).data], [self.pai.id])  # bawaan: tahun aktif
        self.assertEqual(self.client.get(url, {"academic_year": NEXT}).data, [])
        banks = self.client.get(reverse("rpt-description-list"), {"academic_year": NEXT}).data
        self.assertEqual(banks, [])

    def test_locked_while_final(self):
        status = self.finalize()
        params = {"program": self.program.pk, "semester_number": 2, "academic_year": YEAR}
        years = self.client.get(reverse("rpt-curriculum-years"), params).data
        self.assertEqual(years["locked_by"], ["X-RPL"])
        self.assertEqual([y["academic_year"] for y in years["years"]], [NEXT, YEAR])
        curriculum = reverse("rpt-curriculum-detail", args=[self.pai.pk])
        sentence = reverse("rpt-description-detail", args=[self.sentence.pk])
        self.assertEqual(self.client.patch(curriculum, {"order": 5}).status_code, 400)
        self.assertEqual(self.client.delete(curriculum).status_code, 400)
        self.assertEqual(self.client.patch(sentence, {"text": "x"}).status_code, 400)
        self.assertEqual(self.client.delete(sentence).status_code, 400)
        # kalimat Kokurikuler juga terkunci
        res = self.client.post(
            reverse("rpt-description-list"),
            {"program": self.program.pk, "semester_number": 2, "academic_year": YEAR, "text": "x",
             "predicate": Predicate.objects.get(school=self.school, name="Sangat Baik").pk},
        )  # fmt: skip
        self.assertEqual(res.status_code, 400)
        copy = {"program": self.program.pk, "from_semester": 1, "to_semester": 2}
        for name in ("rpt-curriculum-copy-semester", "rpt-description-copy-semester"):
            self.assertEqual(self.client.post(reverse(name), copy).status_code, 400)
        status.state = ReportState.DRAFT
        status.save()
        self.assertEqual(self.client.patch(sentence, {"text": "x"}).status_code, 200)

    def test_copy_skips_locked_target(self):
        self.finalize()
        Curriculum.objects.create(
            school=self.school, program=self.program, semester_number=2, subject=self.make_curriculum("B", "B").subject,
            subject_group=self.general, academic_year=NEXT,
        )  # fmt: skip
        before = Curriculum.objects.filter(academic_year=YEAR).count()
        self.assertEqual(self.copy(from_year=NEXT, to_year=YEAR).data["locked"], 1)
        self.assertEqual(Curriculum.objects.filter(academic_year=YEAR).count(), before)

    def test_migration_gives_each_graded_year_its_own_copy(self):
        student = Student.objects.create(school=self.school, full_name="Ani")
        rows = []
        for group, term in ((self.group, self.term), (self.next_group, self.next_term)):
            ClassMember.objects.create(school=self.school, class_group=group, student=student, number=1)
            rows.append(ReportGrade.objects.create(school=self.school, student=student, curriculum=self.pai, term=term,
                                                   class_group=group, score=60))  # fmt: skip
        Curriculum.objects.update(academic_year="")
        DescriptionBank.objects.update(academic_year="")
        import_module("apps.rapor.migrations.0013_struktur_per_tahun").forwards(apps, None)
        for grade, (group, term) in zip(rows, ((self.group, self.term), (self.next_group, self.next_term))):
            grade.refresh_from_db()
            self.assertEqual(grade.curriculum.academic_year, term.academic_year)
            texts, _ = grades.description_lookup(group, term)
            self.assertEqual(sorted(texts.values()), ["Koku lama", "Lama"])
        self.assertFalse(Curriculum.objects.filter(academic_year="").exists())
        self.assertFalse(DescriptionBank.objects.filter(academic_year="").exists())
