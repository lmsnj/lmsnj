"""Ekspor seluruh data Rapor & Buku Induk satu sekolah: python manage.py export_rapor <berkas.json> --school <kode>

Berkas berisi data pribadi siswa: jangan di-commit dan hapus setelah dipakai.
"""

import json

from django.core.management.base import BaseCommand, CommandError
from django.core.serializers.json import DjangoJSONEncoder

from apps.rapor import transfer


class Command(BaseCommand):
    help = "Ekspor data rapor satu sekolah ke berkas JSON (hanya membaca database)."

    def add_arguments(self, parser):
        parser.add_argument("file")
        parser.add_argument("--school", required=True)

    def handle(self, *args, **options):
        try:
            data = transfer.export_data(transfer.find_school(options["school"]))
        except transfer.TransferError as error:
            raise CommandError(str(error)) from error
        # ASCII murni: aman diunggah lewat File Manager cPanel.
        with open(options["file"], "w", encoding="ascii") as handle:
            json.dump(data, handle, cls=DjangoMicrosecondEncoder)
        for name, rows in data["tables"].items():
            self.stdout.write(f"{name}: {len(rows)}")


class DjangoMicrosecondEncoder(DjangoJSONEncoder):
    """Bawaan Django memotong mikrodetik, padahal isi harus sama persis setelah dipindah."""

    def default(self, value):
        return value.isoformat() if hasattr(value, "isoformat") else super().default(value)
