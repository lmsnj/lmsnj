from apps.academics.models import Classroom, Subject
from apps.accounts.models import Role, User
from apps.common.testing import default_school
from apps.school_settings.models import SchoolFeature

from ..models import AcademicTerm, ClassGroup, Curriculum, Program, SubjectGroup

YEAR = "2025/2026"


def make_user(username, role, school=None, **extra):
    user = User.objects.create_user(
        username=username, password="x", full_name=username.title(), role=role, **extra
    )
    user.schools.add(school or default_school())
    return user


class RaporFixture:
    """Data dasar: sekolah (fitur rapor menyala), admin, guru, wali kelas, satu jurusan & rombel."""

    def make_base(self):
        self.school = default_school()
        SchoolFeature.objects.create(school=self.school, code="rapor", is_active=True)
        self.admin = make_user("admin1", Role.ADMIN)
        self.guru = make_user("guru1", Role.TEACHER)
        self.wali = make_user("wali1", Role.TEACHER)
        self.other_teacher = make_user("guru2", Role.TEACHER)
        self.classroom = Classroom.objects.create(
            school=self.school, name="X RPL", grade="X", major="RPL", academic_year=YEAR
        )
        self.program = Program.objects.create(
            school=self.school,
            program_name="Pengembangan Perangkat Lunak",
            concentration="Rekayasa",
            code="RPL",
        )
        self.term = AcademicTerm.objects.create(
            school=self.school, academic_year=YEAR, semester=2, is_active=True
        )
        self.group = ClassGroup.objects.create(
            school=self.school,
            academic_year=YEAR,
            name="X-RPL",
            grade="X",
            phase="E",
            program=self.program,
            homeroom_teacher=self.wali,
            classroom=self.classroom,
        )
        self.general = SubjectGroup.objects.create(school=self.school, name="Umum", order=1)
        self.vocational = SubjectGroup.objects.create(school=self.school, name="Kejuruan", order=2)

    def make_curriculum(
        self, code, name, group=None, order=0, teacher=None, weights=None, semester=2, year=YEAR
    ):
        subject = Subject.objects.create(school=self.school, code=code, name=name)
        return Curriculum.objects.create(
            school=self.school,
            program=self.program,
            semester_number=semester,
            subject=subject,
            subject_group=group or self.general,
            leger_code=code,
            order=order,
            teacher=teacher,
            weights=weights or [],
            academic_year=year,
        )
