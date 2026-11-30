"""Pilihan (choices) yang dipakai lintas app."""
from django.db import models


class JenisSumber(models.TextChoices):
    """Jenis sumber calon murid (dipakai TargetSumber & nanti promosi.Sumber)."""

    KUNJUNGAN = "kunjungan", "Kunjungan ke MTs/SMP"
    BROSUR = "brosur", "Brosur"
    ACARA = "acara", "Pelatihan/acara"
    REFERENSI = "referensi", "Referensi"
    MEDSOS = "medsos", "Media sosial"
    WALK_IN = "walk_in", "Datang langsung"
    LAINNYA = "lainnya", "Lainnya"


# Proporsi default target per sumber (SPEC bag. 3: 300/150/150/100 dari 700).
# "Brosur & media sosial" (100) dibagi rata menjadi brosur 50 + medsos 50.
PROPORSI_SUMBER_DEFAULT = {
    JenisSumber.KUNJUNGAN: 300,
    JenisSumber.ACARA: 150,
    JenisSumber.REFERENSI: 150,
    JenisSumber.BROSUR: 50,
    JenisSumber.MEDSOS: 50,
}
