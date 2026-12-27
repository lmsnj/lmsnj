from datetime import date

from django.urls import reverse
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role

from .. import lms_sync
from ..models import AcademicTerm, ClassGroup, ClassMember, Curriculum, Program, ReportGrade, Student
from .helpers import YEAR, RaporFixture, make_user


class SuggestCodeTests(APITestCase):
    def test_codes(self):
        self.assertEqual(lms_sync.suggest_code("REKAYASA PERANGKAT LUNAK"), "RPL")
        self.assertEqual(lms_sync.suggest_code("RPL"), "RPL")
        self.assertEqual(lms_sync.suggest_code("TEKNIK KOMPUTER DAN JARINGAN"), "TKJ")
        self.assertEqual(lms_sync.nice_name("DESAIN PRODUKSI DAN BUSANA"), "Desain Produksi dan Busana")


class LmsSyncTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()
        # Kelas LMS kedua dengan nama jurusan panjang (= RPL) dan kelas TKJ tanpa rombel.
        self.xi = Classroom.objects.create(school=self.school, name="XI RPL", grade="XI",
                                           major="REKAYASA PERANGKAT LUNAK", academic_year=YEAR,
                                           homeroom_teacher=self.guru)  # fmt: skip
        self.tkj = Classroom.objects.create(school=self.school, name="X TKJ", grade="X",
                                            major="TEKNIK KOMPUTER DAN JARINGAN", academic_year=YEAR)  # fmt: skip
        self.ani = make_user("ani", Role.STUDENT, classroom=self.classroom, nis="9924/024.085")
        self.budi = make_user("budi", Role.STUDENT, classroom=self.classroom, nis="9924/024.088")
        self.cici = make_user("cici", Role.STUDENT, classroom=self.xi)
        self.dodi = make_user("dodi", Role.STUDENT, classroom=self.tkj, nis="9")
        self.client.force_authenticate(self.admin)

    def post(self, **data):
        return self.client.post(reverse("rpt-lms-sync"), {"academic_year": YEAR, **data}, format="json")

    def test_options(self):
        res = self.client.get(reverse("rpt-lms-sync"))
        self.assertEqual(res.data["academic_year"], YEAR)
        codes = {m["major"]: (m["code"], m["program"]) for m in res.data["majors"]}
        self.assertEqual(codes["RPL"], ("RPL", self.program.pk))
        self.assertEqual(codes["REKAYASA PERANGKAT LUNAK"], ("RPL", self.program.pk))
        self.assertEqual(codes["TEKNIK KOMPUTER DAN JARINGAN"], ("TKJ", None))

    def test_dry_run_saves_nothing(self):
        res = self.post()
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["counts"]["students"], 4)
        self.assertEqual(Student.objects.count(), 0)
        self.assertEqual(ClassGroup.objects.count(), 1)

    def test_sync_creates_and_is_repeatable(self):
        Subject.objects.create(school=self.school, code="PWEB", name="Pemrograman Web")
        TeachingAssignment.objects.create(teacher=self.guru, subject=Subject.objects.get(code="PWEB"),
                                          classroom=self.xi)  # fmt: skip
        res = self.post(dry_run=False, curricula=True)
        counts = res.data["counts"]
        self.assertEqual((counts["programs"], counts["class_groups"], counts["students"], counts["members"]),
                         (1, 2, 4, 4))  # fmt: skip
        self.assertEqual(sorted(Program.objects.values_list("code", flat=True)), ["RPL", "TKJ"])
        xi = ClassGroup.objects.get(classroom=self.xi)
        self.assertEqual(
            (xi.program, xi.grade, xi.phase, xi.homeroom_teacher), (self.program, "XI", "F", self.guru)
        )
        # rombel lama (X-RPL) terhubung lewat kelas LMS, tidak dibuat ganda
        self.assertEqual(
            list(self.group.members.values_list("student__user__username", flat=True)), ["ani", "budi"]
        )
        ani = Student.objects.get(user=self.ani)
        self.assertEqual((ani.nis, ani.entry_year), ("9924/024.085", 2025))
        self.assertEqual(res.data["notes"]["no_nis"]["items"], ["Cici (XI RPL)"])
        # XI = semester 3 & 4
        self.assertEqual(sorted(Curriculum.objects.values_list("semester_number", flat=True)), [3, 4])
        again = self.post(dry_run=False, curricula=True).data["counts"]
        self.assertEqual(sum(again.values()), 0)

    def test_links_existing_student_and_moves_class(self):
        old = Student.objects.create(school=self.school, full_name="Ani Lama", nis="9924/024.085")
        self.post(dry_run=False)
        old.refresh_from_db()
        self.assertEqual(old.user, self.ani)
        self.assertEqual(Student.objects.count(), 4)
        # Ani pindah ke XI RPL di LMS -> ikut pindah rombel
        self.ani.classroom = self.xi
        self.ani.save()
        res = self.post(dry_run=False)
        self.assertEqual(res.data["counts"]["moved"], 1)
        self.assertEqual(ClassMember.objects.get(student=old).class_group.classroom, self.xi)

    def test_members_not_in_lms_removed_only_when_asked_and_without_grades(self):
        self.post(dry_run=False)
        extra = Student.objects.create(school=self.school, full_name="Tamu")
        ClassMember.objects.create(school=self.school, class_group=self.group, student=extra, number=9)
        res = self.post(dry_run=False)
        self.assertEqual(res.data["notes"]["not_in_lms"]["items"], ["Tamu (X-RPL)"])
        curriculum = self.make_curriculum("PAI", "Agama")
        ReportGrade.objects.create(school=self.school, student=extra, curriculum=curriculum, term=self.term,
                                   class_group=self.group, score=80)  # fmt: skip
        self.post(dry_run=False, remove_missing=True)
        self.assertTrue(self.group.members.filter(student=extra).exists())
        ReportGrade.objects.all().delete()
        res = self.post(dry_run=False, remove_missing=True)
        self.assertEqual(res.data["counts"]["removed"], 1)

    def test_operator_only(self):
        self.client.force_authenticate(self.wali)
        self.assertEqual(self.post().status_code, 403)


class TermTests(RaporFixture, APITestCase):
    def setUp(self):
        self.make_base()  # semester aktif YEAR (2025/2026) Genap, rombel X-RPL di YEAR

    def test_current_semester(self):
        self.assertEqual(lms_sync.current_semester("2026/2027", date(2026, 12, 18)), 1)
        self.assertEqual(lms_sync.current_semester("2026/2027", date(2027, 3, 1)), 2)
        self.assertEqual(lms_sync.current_semester("2026/2027", date(2026, 5, 1)), 1)

    def test_terms_created_and_active_moved_only_from_empty_year(self):
        new = Classroom.objects.create(school=self.school, name="X RPL", grade="X", major="RPL",
                                       academic_year="2026/2027")  # fmt: skip
        make_user("eka", Role.STUDENT, classroom=new)
        lms_sync.run(self.school, "2026/2027", dry_run=False)
        self.assertEqual(AcademicTerm.objects.filter(academic_year="2026/2027").count(), 2)
        # semester aktif lama punya rombel -> tidak dipindah
        self.assertEqual(AcademicTerm.objects.get(is_active=True), self.term)
        # semester aktif tahun yang tidak punya rombel -> dipindah ke tahun hasil Ambil dari LMS
        ClassGroup.objects.filter(academic_year=YEAR).delete()
        self.term.report_date = date(2026, 12, 28)
        self.term.save()
        result = lms_sync.run(self.school, "2026/2027", dry_run=False)
        active = AcademicTerm.objects.get(is_active=True)
        self.assertEqual(active.academic_year, "2026/2027")
        self.assertEqual(active.report_date, date(2026, 12, 28))
        self.assertEqual(result["notes"]["active_term"]["total"], 1)
