from django.core.validators import RegexValidator
from django.db import models

from apps.common.files import RandomUploadPath

# Ketat (hanya #rrggbb) karena nilainya dipasang sebagai CSS di halaman publik.
validate_hex_color = RegexValidator(r"^#[0-9a-fA-F]{6}\Z", "Tulis kode warna seperti #1f8a4c.")


class Level(models.TextChoices):
    SD = "sd", "SD"
    MI = "mi", "MI"
    SMP = "smp", "SMP"
    MTS = "mts", "MTs"
    SMA = "sma", "SMA"
    MA = "ma", "MA"
    SMK = "smk", "SMK"


# Tingkat kelas per jenjang, urut dari yang terendah. Tingkat terakhir = lulus saat kenaikan kelas.
LEVEL_GRADES = {
    Level.SD: ["I", "II", "III", "IV", "V", "VI"],
    Level.MI: ["I", "II", "III", "IV", "V", "VI"],
    Level.SMP: ["VII", "VIII", "IX"],
    Level.MTS: ["VII", "VIII", "IX"],
    Level.SMA: ["X", "XI", "XII"],
    Level.MA: ["X", "XI", "XII"],
    Level.SMK: ["X", "XI", "XII"],
}


class ThemeColor(models.TextChoices):
    """Palet warna aplikasi per sekolah. Isi warnanya di frontend/src/index.css ([data-theme])."""

    GREEN = "green", "Hijau"
    TEAL = "teal", "Toska"
    BLUE = "blue", "Biru"
    NAVY = "navy", "Biru Tua"
    PURPLE = "purple", "Ungu"
    MAROON = "maroon", "Merah Marun"
    ORANGE = "orange", "Oranye"
    TEAL_ORANGE = "tealorange", "Toska & Oranye"
    CUSTOM = "custom", "Warna Sendiri"


class School(models.Model):
    """Satu sekolah di bawah yayasan. Kelas dan mapel menempel ke sekolah; data lain (pengampu,
    materi, tugas, asesmen) ikut sekolah dari kelasnya, jadi tidak perlu kolom sekolah sendiri."""

    code = models.SlugField("kode", max_length=20, unique=True, help_text="Singkatan huruf kecil, mis. smknj")
    name = models.CharField("nama sekolah", max_length=100)
    level = models.CharField("jenjang", max_length=3, choices=Level.choices)
    slogan = models.CharField("slogan", max_length=150, blank=True)
    # Kosong = memakai logo bawaan (placeholder) di frontend.
    logo = models.FileField("logo", upload_to=RandomUploadPath("schools"), blank=True)
    theme_color = models.CharField(
        "warna tema", max_length=10, choices=ThemeColor.choices, default=ThemeColor.GREEN
    )
    # Hanya dipakai tema "custom": paletnya dihitung di frontend (utils/palette.js). Aksen kosong = kuning.
    theme_primary = models.CharField("warna utama", max_length=7, blank=True, validators=[validate_hex_color])
    theme_accent = models.CharField("warna aksen", max_length=7, blank=True, validators=[validate_hex_color])
    # Sekolah nonaktif tidak bisa dibuka lagi, tetapi datanya tetap tersimpan.
    is_active = models.BooleanField("aktif", default=True)
    updated_at = models.DateTimeField("diubah", auto_now=True)

    class Meta:
        verbose_name = "sekolah"
        verbose_name_plural = "sekolah"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def grades(self):
        return LEVEL_GRADES[self.level]
