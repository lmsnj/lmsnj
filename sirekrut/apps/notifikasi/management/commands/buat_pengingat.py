"""
Buat pengingat harian (mode gateway): tugas H-3/terlambat ke penanggung jawab, dan
ringkasan calon yang perlu di-follow-up ke tiap petugas.

Jalankan sekali sehari lewat cron, contoh pukul 07.00:
    0 7 * * * cd /home/akun/sirekrut && venv/bin/python manage.py buat_pengingat
Pesan masuk antrian lalu dikirim oleh `kirim_wa`.
"""
from django.core.management.base import BaseCommand

from apps.notifikasi.pengingat import buat_pengingat_semua


class Command(BaseCommand):
    help = "Masukkan pengingat tugas & follow-up hari ini ke antrian WA."

    def handle(self, *args, **opts):
        hasil = buat_pengingat_semua()
        for nama, (tugas, followup) in hasil.items():
            self.stdout.write(f"{nama}: {tugas} pengingat tugas, {followup} ringkasan follow-up.")
        if not hasil:
            self.stdout.write("Tidak ada sekolah dengan mode gateway aktif.")
