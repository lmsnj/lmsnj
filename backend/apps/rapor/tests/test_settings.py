from datetime import date

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import Role
from apps.monitoring.models import LeadershipAccess
from apps.school_settings.models import SchoolFeature
from apps.schools.models import Level, School

from .. import services
from ..models import AcademicTerm, ClassMember, Predicate, Signatory, Student, SubjectGroup
from .helpers import YEAR, RaporFixture, make_user


class AccessTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()

    def test_feature_off_blocks_everything(self):
        SchoolFeature.objects.filter(school=self.school, code="rapor").update(is_active=False)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(reverse("rpt-program-list")).status_code, 403)
        res = self.client.get(reverse("rpt-access"))
        self.assertEqual(res.data["feature"], False)
        self.assertEqual(res.data["allowed"], False)

    def test_student_has_no_access(self):
        self.client.force_authenticate(make_user("siswa1", Role.STUDENT))
        self.assertEqual(self.client.get(reverse("rpt-program-list")).status_code, 403)

    def test_teacher_reads_but_cannot_write_settings(self):
        self.client.force_authenticate(self.guru)
        self.assertEqual(self.client.get(reverse("rpt-program-list")).status_code, 200)
        res = self.client.post(
            reverse("rpt-program-list"), {"program_name": "A", "concentration": "B", "code": "X"}
        )
        self.assertEqual(res.status_code, 403)
        res = self.client.post(reverse("rpt-predicate-list"), {"name": "A", "min_score": 0, "max_score": 10})
        self.assertEqual(res.status_code, 403)

    def test_curriculum_lead_manages_predicates_not_programs(self):
        LeadershipAccess.objects.create(school=self.school, user=self.guru, position="waka_kurikulum")
        self.client.force_authenticate(self.guru)
        res = self.client.post(reverse("rpt-predicate-list"), {"name": "A", "min_score": 0, "max_score": 10})
        self.assertEqual(res.status_code, 201, res.data)
        res = self.client.post(
            reverse("rpt-program-list"), {"program_name": "A", "concentration": "B", "code": "X"}
        )
        self.assertEqual(res.status_code, 403)

    def test_data_of_other_school_is_hidden(self):
        other = School.objects.create(code="lain", name="Sekolah Lain", level=Level.SMK)
        SchoolFeature.objects.create(school=other, code="rapor", is_active=True)
        other_admin = make_user("admin2", Role.ADMIN, school=other)
        self.client.force_authenticate(other_admin)
        res = self.client.get(reverse("rpt-program-list"))
        self.assertEqual(res.data, [])
        self.assertEqual(
            self.client.get(reverse("rpt-class-group-detail", args=[self.group.pk])).status_code, 404
        )


class SettingsTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        self.client.force_authenticate(self.admin)

    def test_profile_defaults_to_school_name_and_updates(self):
        res = self.client.get(reverse("rpt-profile"))
        self.assertEqual(res.data["name"], self.school.name)
        res = self.client.patch(reverse("rpt-profile"), {"npsn": "123", "signing_city": "Kota A"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["signing_city"], "Kota A")

    def test_signatory_period_and_lookup(self):
        url = reverse("rpt-signatory-list")
        data = {
            "position": "Kepala Sekolah",
            "name": "Lama",
            "id_label": "NIUP",
            "id_number": "111",
            "starts_on": "2020-07-01",
            "ends_on": "2025-06-30",
        }
        self.assertEqual(self.client.post(url, data).status_code, 201)
        clash = {**data, "name": "Baru", "id_number": "222", "starts_on": "2025-01-01", "ends_on": ""}
        res = self.client.post(url, clash)
        self.assertEqual(res.status_code, 400)
        res = self.client.post(url, {**clash, "starts_on": "2025-07-01"})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(
            services.signatory_on(self.school, "kepala sekolah", date(2024, 1, 1)).id_number, "111"
        )
        self.assertEqual(
            services.signatory_on(self.school, "Kepala Sekolah", date(2026, 7, 8)).id_number, "222"
        )
        res = self.client.get(
            reverse("rpt-signatory-active"), {"position": "Kepala Sekolah", "date": "2026-07-08"}
        )
        self.assertEqual(res.data["name"], "Baru")

    def test_only_one_active_term(self):
        res = self.client.post(reverse("rpt-term-list"), {"academic_year": "2026/2027", "semester": 1})
        self.assertEqual(res.status_code, 201, res.data)
        self.client.post(reverse("rpt-term-activate", args=[res.data["id"]]))
        self.assertEqual(
            list(AcademicTerm.objects.filter(is_active=True).values_list("id", flat=True)), [res.data["id"]]
        )
        res = self.client.post(reverse("rpt-term-list"), {"academic_year": "2026/2027", "semester": 1})
        self.assertEqual(res.status_code, 400)

    def test_semester_number_from_grade_and_entry_year(self):
        self.assertEqual(services.semester_number(self.group, self.term), 2)
        self.group.grade = "XI"
        self.assertEqual(services.semester_number(self.group, self.term), 4)
        odd = AcademicTerm(academic_year="2024/2025", semester=1)
        self.assertEqual(services.semester_number_from_entry(2024, odd), 1)

    def test_class_group_validation(self):
        url = reverse("rpt-class-group-list")
        base = {
            "academic_year": YEAR,
            "name": "X-TKJ",
            "grade": "X",
            "phase": "E",
            "program": self.program.pk,
        }
        self.assertEqual(self.client.post(url, {**base, "grade": "VII"}).status_code, 400)
        student = make_user("siswa9", Role.STUDENT)
        self.assertEqual(self.client.post(url, {**base, "homeroom_teacher": student.pk}).status_code, 400)
        self.assertEqual(self.client.post(url, {**base, "name": "X-RPL"}).status_code, 400)
        self.assertEqual(self.client.post(url, base).status_code, 201)

    def test_members_move_keeps_history(self):
        target = self.client.post(
            reverse("rpt-class-group-list"),
            {"academic_year": YEAR, "name": "X-RPL 2", "grade": "X", "program": self.program.pk},
        ).data
        ani = Student.objects.create(school=self.school, full_name="Ani")
        res = self.client.post(
            reverse("rpt-class-group-add-members", args=[self.group.pk]),
            {"students": [ani.pk]},
            format="json",
        )
        self.assertEqual(res.data["added"], 1)
        # sudah di rombel lain pada TA yang sama -> ditolak
        res = self.client.post(
            reverse("rpt-class-group-add-members", args=[target["id"]]), {"students": [ani.pk]}, format="json"
        )
        self.assertEqual(res.status_code, 400)
        res = self.client.post(
            reverse("rpt-class-group-move-member", args=[self.group.pk]),
            {"student": ani.pk, "target": target["id"]},
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(
            list(ClassMember.objects.filter(student=ani).values_list("class_group_id", flat=True)),
            [target["id"]],
        )

    def test_predicates_starter_and_overlap(self):
        self.assertEqual(
            self.client.post(reverse("rpt-predicate-starter")).data["created"], 3
        )  # kelompok sudah ada
        self.assertEqual(Predicate.objects.filter(school=self.school).count(), 3)
        self.assertEqual(SubjectGroup.objects.filter(school=self.school).count(), 2)
        res = self.client.post(
            reverse("rpt-predicate-list"), {"name": "Istimewa", "min_score": 95, "max_score": 100}
        )
        self.assertEqual(res.status_code, 400)
        predicates = list(Predicate.objects.filter(school=self.school))
        self.assertEqual(services.predicate_for(predicates, 79).name, "Baik")
        self.assertEqual(services.predicate_for(predicates, 80).name, "Sangat Baik")

    def test_curriculum_weights_and_copy(self):
        subject = self.make_curriculum("PAI", "Pendidikan Agama").subject
        url = reverse("rpt-curriculum-list")
        base = {
            "program": self.program.pk,
            "semester_number": 1,
            "subject": subject.pk,
            "subject_group": self.general.pk,
            "leger_code": "PAI",
        }
        bad = {**base, "weights": [{"label": "SAS", "title_contains": "SAS", "weight": 60}]}
        self.assertEqual(self.client.post(url, bad, format="json").status_code, 400)
        good = {
            **base,
            "weights": [
                {"label": "Formatif", "title_contains": "", "weight": 40},
                {"label": "SAS", "title_contains": "SAS", "weight": 60},
            ],
        }
        self.assertEqual(self.client.post(url, good, format="json").status_code, 201)
        self.assertEqual(self.client.post(url, good, format="json").status_code, 400)  # kembar
        res = self.client.post(
            reverse("rpt-curriculum-copy-semester"),
            {"program": self.program.pk, "from_semester": 2, "to_semester": 3},
        )
        self.assertEqual(res.data["copied"], 1)

    def test_description_bank_copy(self):
        services.create_starters(self.school)
        item = self.make_curriculum("PAI", "Pendidikan Agama")
        good = Predicate.objects.get(school=self.school, name="Baik")
        res = self.client.post(
            reverse("rpt-description-list"),
            {
                "program": self.program.pk,
                "semester_number": 2,
                "curriculum": item.pk,
                "predicate": good.pk,
                "text": "Baik.",
            },
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.make_curriculum("PAI3", "x", semester=3)  # mapel lain, tidak dicocokkan
        item.pk = None
        item.semester_number = 3
        item.save()
        res = self.client.post(
            reverse("rpt-description-copy-semester"),
            {"program": self.program.pk, "from_semester": 2, "to_semester": 3},
        )
        self.assertEqual(res.data["copied"], 1)

    def test_signatory_requires_operator(self):
        self.client.force_authenticate(self.guru)
        res = self.client.post(
            reverse("rpt-signatory-list"), {"position": "K", "name": "x", "starts_on": "2020-01-01"}
        )
        self.assertEqual(res.status_code, 403)
        self.assertFalse(Signatory.objects.exists())
