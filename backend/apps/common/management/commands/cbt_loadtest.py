"""Data uji beban ujian CBT (Lembar Asesmen) di server asli, lalu dihapus lagi.

    python manage.py cbt_loadtest setup --school smknj --students 30 --password <password>
    python manage.py cbt_loadtest cleanup --school smknj

Semua data berawalan "ujibeban" (akun, mapel UJIBEBAN, kelas "ZZ Uji Beban CBT") dan terpisah dari data asli:
kelas & mapel sendiri, jadi tidak muncul di kelas/mapel guru dan siswa sungguhan. `cleanup` menghapus
semuanya termasuk pengerjaan.
"""

from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.assessments.models import Assessment, Attempt, Question
from apps.schools.models import School

PREFIX = "ujibeban"
SUBJECT_CODE = "UJIBEBAN"
CLASS_NAME = "ZZ Uji Beban CBT"
QUESTION_COUNT = 40


class Command(BaseCommand):
    help = "Siapkan (setup) atau hapus (cleanup) data uji beban ujian CBT."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["setup", "cleanup"])
        parser.add_argument("--school", required=True, help="kode sekolah, mis. smknj")
        parser.add_argument("--students", type=int, default=30)
        parser.add_argument("--password", default="", help="password semua akun uji (wajib untuk setup)")

    def handle(self, action, school, students, password, **options):
        school = School.objects.filter(code=school).first()
        if school is None:
            raise CommandError("Kode sekolah tidak dikenal.")
        if action == "cleanup":
            return self.cleanup(school)
        if len(password) < 8:
            raise CommandError("Isi --password minimal 8 karakter.")
        self.setup(school, students, password)

    @transaction.atomic
    def setup(self, school, count, password):
        hashed = make_password(password)
        subject, _ = Subject.objects.get_or_create(
            school=school, code=SUBJECT_CODE, defaults={"name": "Uji Beban CBT"}
        )
        year = (
            Classroom.objects.filter(school=school)
            .order_by("-academic_year")
            .values_list("academic_year", flat=True)
            .first()
            or "2026/2027"
        )
        classroom, _ = Classroom.objects.get_or_create(
            school=school,
            name=CLASS_NAME,
            academic_year=year,
            defaults={"grade": school.grades[0], "major": "UJI"},
        )
        teacher = self.user(f"{PREFIX}.guru", "Guru Uji Beban", Role.TEACHER, hashed, school)
        assignment, _ = TeachingAssignment.objects.get_or_create(
            teacher=teacher, subject=subject, classroom=classroom
        )
        for n in range(1, count + 1):
            self.user(
                f"{PREFIX}{n:02d}", f"Siswa Uji {n:02d}", Role.STUDENT, hashed, school, classroom=classroom
            )

        assessment = Assessment.objects.filter(teaching_assignment=assignment).first()
        if assessment is None:
            assessment = Assessment.objects.create(
                teaching_assignment=assignment,
                title="Uji Beban CBT",
                due_at=timezone.now() + timedelta(days=2),
                duration_minutes=90,
                passing_score=75,
                shuffle_questions=True,
                shuffle_choices=True,
                is_published=True,
                created_by=teacher,
            )
            Question.objects.bulk_create(
                Question(
                    assessment=assessment,
                    order=n,
                    text=f"Soal uji nomor {n}. Pilih jawaban yang paling tepat dari pilihan berikut.",
                    choices=[f"Pilihan {letter} untuk soal {n}" for letter in "ABCDE"],
                    correct_choice=n % 5,
                )
                for n in range(1, QUESTION_COUNT + 1)
            )
        self.stdout.write(
            self.style.SUCCESS(f"Siap: {count} siswa ({PREFIX}01..), asesmen id {assessment.id}")
        )

    def user(self, username, full_name, role, hashed, school, classroom=None):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"full_name": full_name, "role": role, "password": hashed, "classroom": classroom},
        )
        if not created:
            if user.role != role or not username.startswith(PREFIX):
                raise CommandError(f"Akun {username} sudah ada dan bukan akun uji.")
            user.password, user.classroom, user.is_active = hashed, classroom, True
            user.save(update_fields=["password", "classroom", "is_active"])
        user.schools.add(school)
        return user

    @transaction.atomic
    def cleanup(self, school):
        assessments = Assessment.objects.filter(
            teaching_assignment__subject__school=school, teaching_assignment__subject__code=SUBJECT_CODE
        )
        attempts = Attempt.objects.filter(assessment__in=assessments).delete()[0]
        assessments.delete()
        TeachingAssignment.objects.filter(subject__school=school, subject__code=SUBJECT_CODE).delete()
        users = User.objects.filter(username__startswith=PREFIX, role__in=[Role.STUDENT, Role.TEACHER])
        user_count = users.count()
        users.delete()
        Classroom.objects.filter(school=school, name=CLASS_NAME).delete()
        Subject.objects.filter(school=school, code=SUBJECT_CODE).delete()
        self.stdout.write(self.style.SUCCESS(f"Dihapus: {user_count} akun uji, {attempts} data pengerjaan."))
