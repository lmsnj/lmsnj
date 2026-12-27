from django.apps import AppConfig


class RaporConfig(AppConfig):
    """Rapor & Buku Induk (docs/PRD-rapor.md). Semua tabelnya berawalan rpt_ dan hanya MEMBACA
    tabel lama (akun, kelas, mapel, asesmen) lewat foreign key."""

    name = "apps.rapor"
    verbose_name = "Rapor & Buku Induk"
