"""Impor berkas export_rapor ke sekolah yang data rapornya masih kosong:

    python manage.py import_rapor <berkas.json> --school <kode> [--create-subjects]
        [--rename-subjects | --keep-subject-names] [--allow-missing] [--save]

Tanpa --save hanya memeriksa. Cadangkan database sebelum memakai --save.
"""

import json

from django.core.management.base import BaseCommand, CommandError

from apps.rapor import transfer


class Command(BaseCommand):
    help = "Impor data rapor satu sekolah dari berkas export_rapor (bawaan: hanya memeriksa)."

    def add_arguments(self, parser):
        parser.add_argument("file")
        parser.add_argument("--school", required=True)
        parser.add_argument("--create-subjects", action="store_true", help="Buat mapel yang belum ada")
        names = parser.add_mutually_exclusive_group()
        names.add_argument("--rename-subjects", action="store_true", help="Pakai nama mapel dari berkas")
        names.add_argument("--keep-subject-names", action="store_true", help="Pertahankan nama mapel di sini")
        parser.add_argument(
            "--allow-missing", action="store_true", help="Kosongkan tautan akun/kelas yang tak cocok"
        )
        parser.add_argument("--save", action="store_true")

    def handle(self, *args, **options):
        with open(options["file"], encoding="utf-8") as handle:
            data = json.load(handle)
        keys = ("save", "create_subjects", "rename_subjects", "keep_subject_names", "allow_missing")
        try:
            report = transfer.import_data(
                transfer.find_school(options["school"]), data, **{key: options[key] for key in keys}
            )
        except transfer.TransferError as error:
            raise CommandError(str(error)) from error
        issues = report["issues"]
        self._list("Akun tidak cocok", issues["users"])
        self._list("Kelas tidak ada", issues["classrooms"])
        self._list("Mapel baru", [f"{s['code']} {s['name']}" for s in issues["new_subjects"]])
        self._list(
            "Nama mapel berbeda",
            [
                f"{s['code']}: di sini '{s['server_name']}', di berkas '{s['name']}'"
                for s in issues["renamed_subjects"]
            ],
        )
        for name, count in report["counts"].items():
            self.stdout.write(f"{name}: {count}")
        if report["blockers"]:
            raise CommandError("BELUM BISA DIIMPOR. " + " ".join(report["blockers"]))
        self.stdout.write(f"Baris tidak sama: {report['wrong']}")
        self.stdout.write(
            "TERSIMPAN." if report["saved"] else "LOLOS PERIKSA, belum disimpan (tambahkan --save)."
        )

    def _list(self, title, lines):
        self.stdout.write(f"{title}: {len(lines)}")
        for line in lines:
            self.stdout.write(f"   - {line}")
