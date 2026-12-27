"""Impor semua rapor lama dalam satu folder:

    python manage.py import_rapor_history <folder> --school <kode> [--save] [--create-subjects] [--round-scores]

Tanpa --save hanya memeriksa. File "UPDATE ..." didahulukan; semester yang sudah diambil darinya dilewati di file biasa
jurusan & angkatan yang sama, supaya versi lama tidak menimpa versi resmi. Tiap file: semua atau tidak sama sekali.
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import Role, User
from apps.rapor import history_import
from apps.schools.models import School


class Command(BaseCommand):
    help = "Impor semua file rapor lama dalam satu folder (bawaan: hanya memeriksa)."

    def add_arguments(self, parser):
        parser.add_argument("folder")
        parser.add_argument("--school", required=True)
        parser.add_argument("--save", action="store_true")
        parser.add_argument("--create-subjects", action="store_true")
        parser.add_argument("--round-scores", action="store_true")
        parser.add_argument("--warnings", action="store_true", help="Tampilkan semua catatan")

    def handle(self, *args, **options):
        school = School.objects.filter(code=options["school"]).first()
        if school is None:
            raise CommandError(f"Sekolah '{options['school']}' tidak ditemukan.")
        folder = Path(options["folder"])
        files = [p for p in folder.glob("*.xlsx") if history_import.cohort_of(p.name)]
        if not files:
            raise CommandError("Tidak ada file rapor ([TAHUN-TAHUN] RAPOR JURUSAN.xlsx) di folder itu.")
        user = User.objects.filter(role=Role.FOUNDATION, is_active=True).order_by("id").first()
        files.sort(
            key=lambda p: (history_import.cohort_of(p.name), not history_import.is_update_file(p.name))
        )
        done, failed = {}, 0
        for path in files:
            cohort = history_import.cohort_of(path.name)
            taken = done.setdefault(cohort, set())
            semesters = [n for n in range(1, 7) if n not in taken]
            with path.open("rb") as handle:
                result = history_import.run_import(
                    school, user, handle, semesters=semesters, dry_run=not options["save"], confirm_update=True,
                    create_subjects=options["create_subjects"], round_scores=options["round_scores"],
                )  # fmt: skip
            counts, errors = result["counts"], result["errors"]
            failed += bool(errors)
            state = "GAGAL" if errors else ("disimpan" if result["saved"] else "lolos periksa")
            self.stdout.write(f"{path.name}: {state}, {counts['grades_created']} nilai baru")
            for sheet in result["sheets"]:
                if sheet["status"] == "imported" and not errors:
                    taken.add(sheet["semester"])
                    self.stdout.write(
                        f"   smt {sheet['semester']} {sheet['academic_year']} {sheet.get('class_group')}: "
                        f"{sheet['students']} siswa, beda rata-rata {len(sheet['mismatches'])}"
                    )
            for item in result["created_subjects"]:
                self.stdout.write(f"   mapel baru: {item['code']} {item['name']}")
            for text in errors:
                self.stdout.write(f"   ! {text}")
            if options["warnings"]:
                for text in result["warnings"]:
                    self.stdout.write(f"   - {text}")
        self.stdout.write(f"Selesai: {len(files) - failed} file baik, {failed} gagal.")
