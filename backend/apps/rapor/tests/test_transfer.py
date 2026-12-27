"""Pindah data rapor antar server: id berbeda, isi & tanggal sama, tidak menimpa, tidak salah orang."""

import json
import tempfile
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.academics.models import Classroom, Subject
from apps.accounts.models import Role, User

from .. import services, transfer
from ..models import ClassGroup, ClassMember, Curriculum, DocumentIssue, ReportGrade, Student
from .helpers import RaporFixture, make_user

OLD = datetime(2024, 7, 1, 3, 4, 5, 123456, tzinfo=timezone.utc)


class TransferTests(RaporFixture, TestCase):
    def setUp(self):
        self.make_base()
        services.create_starters(self.school)
        self.curriculum = self.make_curriculum("PAI", "Pendidikan Agama", teacher=self.guru)
        account = make_user("ani", Role.STUDENT)
        ani = Student.objects.create(school=self.school, full_name="Ani", nisn="0100000132", user=account)
        ClassMember.objects.create(school=self.school, class_group=self.group, student=ani, number=1)
        ReportGrade.objects.create(school=self.school, student=ani, curriculum=self.curriculum, term=self.term,
                                   class_group=self.group, score=88, updated_by=self.admin)  # fmt: skip
        new = self.issue(ani, "KODEBARU")
        self.issue(ani, "KODELAMA", replaced_by=new)
        Student.objects.update(created_at=OLD, updated_at=OLD)
        ClassMember.objects.update(joined_at=OLD)
        self.file = Path(tempfile.mkdtemp()) / "rapor.json"
        self.addCleanup(lambda: (self.file.unlink(missing_ok=True), self.file.parent.rmdir()))
        call_command("export_rapor", str(self.file), school=self.school.code, stdout=StringIO())

    def issue(self, student, code, **extra):
        return DocumentIssue.objects.create(school=self.school, student=student, kind="rapor", term=self.term,
                                            code=code, fingerprint=code, student_name="Ani", **extra)  # fmt: skip

    def become_server(self):
        """Kosongkan rapor lalu buat ulang akun, kelas, mapel dengan id lain (urutan dibalik)."""
        for model in reversed(transfer.transfer_models()):
            model.objects.all().delete()
        Subject.objects.all().delete()
        Classroom.objects.all().delete()
        people = list(User.objects.order_by("-id").values_list("username", "role"))
        User.objects.all().delete()
        for username, role in people:
            make_user(username, role)
        Subject.objects.create(school=self.school, code="LAIN", name="Mapel Lain")
        Subject.objects.create(school=self.school, code="PAI", name="Pendidikan Agama")
        Classroom.objects.create(
            school=self.school, name="X TKJ", grade="X", major="TKJ", academic_year="2025/2026"
        )
        Classroom.objects.create(
            school=self.school, name="X RPL", grade="X", major="RPL", academic_year="2025/2026"
        )

    def run_import(self, **options):
        out = StringIO()
        call_command("import_rapor", str(self.file), school=self.school.code, stdout=out, **options)
        return out.getvalue()

    def test_dry_run_saves_nothing(self):
        self.become_server()
        self.assertIn("belum disimpan", self.run_import())
        self.assertFalse(Student.objects.exists())

    def test_save_links_by_natural_key_and_keeps_dates(self):
        self.become_server()
        self.assertIn("TERSIMPAN", self.run_import(save=True))
        grade = ReportGrade.objects.get()
        self.assertEqual((grade.score, grade.student.user.username), (88, "ani"))
        self.assertEqual((grade.curriculum.subject.code, grade.curriculum.teacher.username), ("PAI", "guru1"))
        self.assertEqual(grade.updated_by.username, "admin1")
        group = ClassGroup.objects.get()
        self.assertEqual((group.classroom.name, group.homeroom_teacher.username), ("X RPL", "wali1"))
        self.assertEqual((grade.student.updated_at, ClassMember.objects.get().joined_at), (OLD, OLD))
        self.assertEqual(DocumentIssue.objects.get(code="KODELAMA").replaced_by.code, "KODEBARU")
        # auto_now kembali normal setelah impor.
        grade.student.save()
        self.assertGreater(grade.student.updated_at, OLD)

    def test_refuses_when_not_empty(self):
        with self.assertRaisesMessage(CommandError, "sudah ada"):
            self.run_import(save=True)

    def test_same_username_other_person_is_not_linked(self):
        self.become_server()
        User.objects.filter(username="ani").update(full_name="Budi")
        with self.assertRaisesMessage(CommandError, "BELUM BISA"):
            self.run_import(save=True)
        self.assertFalse(Student.objects.exists())
        self.run_import(save=True, allow_missing=True)
        self.assertIsNone(Student.objects.get().user)

    def test_subject_differences_need_a_choice(self):
        self.become_server()
        Subject.objects.filter(code="PAI").update(name="PAI Lama")
        with self.assertRaisesMessage(CommandError, "nama mapel"):
            self.run_import(save=True)
        self.run_import(rename_subjects=True)
        self.assertEqual(Subject.objects.get(code="PAI").name, "PAI Lama")
        self.run_import(save=True, rename_subjects=True)
        self.assertEqual(Subject.objects.get(code="PAI").name, "Pendidikan Agama")

    def test_missing_subject_created_only_on_request(self):
        self.become_server()
        Subject.objects.filter(code="PAI").delete()
        with self.assertRaisesMessage(CommandError, "belum ada di server"):
            self.run_import(save=True)
        self.run_import(save=True, create_subjects=True)
        self.assertEqual(Curriculum.objects.get().subject.name, "Pendidikan Agama")

    def test_wrong_school_refused(self):
        data = json.loads(self.file.read_text())
        with self.assertRaises(transfer.TransferError):
            transfer.import_data(self.school, {**data, "school": "lain"})

    def test_all_rapor_tables_are_listed(self):
        from django.apps import apps

        self.assertEqual(set(transfer.transfer_models()), set(apps.get_app_config("rapor").get_models()))
