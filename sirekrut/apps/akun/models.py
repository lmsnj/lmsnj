from django.conf import settings
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import models

from apps.core.models import BaseModel


class Peran(models.TextChoices):
    SUPER_ADMIN = "super_admin", "Super Admin (CV)"
    KEPALA_SEKOLAH = "kepala_sekolah", "Kepala Sekolah"
    ADMIN_SEKOLAH = "admin_sekolah", "Ketua Humas / Admin Sekolah"
    ANGGOTA = "anggota", "Anggota Tim / Panitia"
    PEREKRUT = "perekrut", "Perekrut (hanya input & pantau siswa bawaannya)"


# Nama Django Group untuk tiap peran (izin diatur di apps.akun.peran)
NAMA_GRUP = {p.value: p.label for p in Peran}


class Profil(BaseModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profil", verbose_name="pengguna"
    )
    peran = models.CharField("peran", max_length=20, choices=Peran.choices, default=Peran.ANGGOTA)
    sekolah = models.ForeignKey(
        "sekolah.Sekolah",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="profil_set",
        verbose_name="sekolah",
        help_text="Wajib untuk semua peran kecuali Super Admin.",
    )
    no_wa = models.CharField("no. WhatsApp", max_length=20, blank=True)
    jabatan = models.CharField("jabatan", max_length=100, blank=True,
                               help_text="Mis. Waka Humas, Waka Kurikulum, Kajur RPL.")
    wajib_rekrut = models.BooleanField(
        "wajib membawa siswa (guru sertifikasi)", default=False,
        help_text="Otomatis mendapat link/QR perekrut dan dihitung di laporan Kewajiban Rekrut.")

    class Meta:
        verbose_name = "profil"
        verbose_name_plural = "profil"

    def __str__(self):
        return f"{self.user.get_username()} ({self.get_peran_display()})"

    @property
    def is_super_admin(self):
        return self.peran == Peran.SUPER_ADMIN

    def clean(self):
        if self.peran != Peran.SUPER_ADMIN and not self.sekolah_id:
            raise ValidationError({"sekolah": "Pilih sekolah untuk peran ini."})

    def save(self, *args, **kwargs):
        if self.peran == Peran.SUPER_ADMIN:
            self.sekolah = None
            if not self.user.is_staff:  # Super Admin boleh membuka Admin Django
                self.user.is_staff = True
                self.user.save(update_fields=["is_staff"])
        super().save(*args, **kwargs)
        self.sinkron_grup()

    def sinkron_grup(self):
        """User hanya berada di satu grup peran: grup sesuai `peran`."""
        semua = Group.objects.filter(name__in=NAMA_GRUP.values())
        self.user.groups.remove(*semua)
        grup, _ = Group.objects.get_or_create(name=NAMA_GRUP[self.peran])
        self.user.groups.add(grup)
