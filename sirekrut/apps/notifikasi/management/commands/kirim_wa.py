"""
Kirim pesan WA yang ada di antrian (mode gateway).

Jalankan lewat cron setiap menit, contoh cPanel:
    * * * * * cd /home/akun/sirekrut && venv/bin/python manage.py kirim_wa >> logs/wa.log 2>&1

Kunci berkas mencegah dua proses berjalan bersamaan (pesan tidak terkirim dobel).
"""
import os
import tempfile
import time

from django.core.management.base import BaseCommand

from apps.notifikasi.wa import proses_antrian

BERKAS_KUNCI = os.path.join(tempfile.gettempdir(), "sirekrut-kirim-wa.lock")
KUNCI_BASI_DETIK = 15 * 60


class Command(BaseCommand):
    help = "Kirim pesan WhatsApp dari antrian (mode gateway) dengan jeda antar pesan."

    def add_arguments(self, parser):
        parser.add_argument("--batas", type=int, default=20, help="Maksimal pesan per jalan (default 20).")
        parser.add_argument("--tanpa-jeda", action="store_true", help="Jangan menunggu antar pesan (untuk uji).")

    def handle(self, *args, batas, tanpa_jeda, **opts):
        if os.path.exists(BERKAS_KUNCI) and time.time() - os.path.getmtime(BERKAS_KUNCI) < KUNCI_BASI_DETIK:
            self.stdout.write("Proses kirim_wa lain masih berjalan, dilewati.")
            return
        with open(BERKAS_KUNCI, "w") as f:
            f.write(str(os.getpid()))
        try:
            terkirim, gagal, ditunda = proses_antrian(batas=batas, tidur=None if tanpa_jeda else time.sleep)
        finally:
            try:
                os.remove(BERKAS_KUNCI)
            except FileNotFoundError:
                pass
        self.stdout.write(f"Terkirim {terkirim}, gagal {gagal}, ditunda {ditunda}.")
