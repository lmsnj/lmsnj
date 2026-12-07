"""Hash password yang lebih ringan untuk server sekolah (1 inti CPU).

Bawaan Django 6.1 = PBKDF2 1.500.000 putaran: satu login sekitar 1,8 detik CPU di hosting. Saat ujian,
puluhan siswa login hampir bersamaan sehingga CPU penuh dan permintaan lain ikut tertolak (503).
300.000 putaran = sekitar 5x lebih cepat dan tetap memakai algoritma yang sama (pbkdf2_sha256).
Hash lama (1,5 juta, atau 100.000 dari impor) tetap bisa dipakai login, lalu otomatis disimpan ulang
dengan jumlah putaran ini (Django `must_update`). Login juga dibatasi throttle (accounts/throttles.py).
"""

from django.contrib.auth.hashers import PBKDF2PasswordHasher


class SchoolPBKDF2PasswordHasher(PBKDF2PasswordHasher):
    iterations = 300_000
