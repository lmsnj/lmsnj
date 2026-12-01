"""Perekrut referensi (SPEC bag. 7.5): alumni, wali santri, guru, guru BK mitra, dll."""
import secrets

from django.conf import settings
from django.db import models, transaction
from django.urls import reverse

from apps.core.choices import JenisSumber
from apps.core.models import DataPeriodeMixin, SekolahScopedModel
from apps.promosi.models import HURUF_KODE, Sumber


def buat_kode_ref():
    return "".join(secrets.choice(HURUF_KODE) for _ in range(6))


def buat_token_dashboard():
    return secrets.token_urlsafe(24)  # ±32 karakter, tidak bisa ditebak


class Perekrut(DataPeriodeMixin, SekolahScopedModel):
    class Kategori(models.TextChoices):
        ALUMNI = "alumni", "Alumni"
        SISWA = "siswa", "Siswa aktif"
        GURU = "guru", "Guru/karyawan"
        WALI_SANTRI = "wali_santri", "Wali santri/wali murid"
        GURU_BK_MITRA = "guru_bk_mitra", "Guru BK mitra"
        LAINNYA = "lainnya", "Lainnya"

    periode = models.ForeignKey("sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="perekrut_set",
                                verbose_name="periode")
    nama = models.CharField("nama", max_length=150)
    kategori = models.CharField("kategori", max_length=20, choices=Kategori.choices, default=Kategori.ALUMNI)
    no_wa = models.CharField("no. WhatsApp", max_length=20, blank=True)
    kode_ref = models.SlugField("kode referensi", max_length=12, unique=True, editable=False)
    token_dashboard = models.CharField("token dashboard", max_length=64, unique=True, editable=False)
    is_aktif = models.BooleanField("aktif", default=True)
    keterangan_hadiah = models.TextField(
        "keterangan apresiasi/hadiah", blank=True,
        help_text="Ditampilkan di dashboard perekrut, mis. “Rp50.000 per calon yang daftar ulang”.",
    )
    sumber = models.OneToOneField(Sumber, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                  related_name="perekrut", verbose_name="sumber")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="perekrut_akun",
        verbose_name="akun guru/staf", help_text="Untuk guru/staf SMK yang punya akun (dipakai laporan kewajiban).")
    sekolah_asal = models.ForeignKey(
        "promosi.SekolahAsal", on_delete=models.SET_NULL, null=True, blank=True, related_name="pj_insentif",
        verbose_name="PJ untuk sekolah asal",
        help_text="Isi bila orang ini guru BK/penanggung jawab di MTs/SMP tersebut: semua siswa dari sekolah itu "
                  "dihitung untuknya (sesuai kebijakan skema insentif).")

    class Meta:
        verbose_name = "perekrut"
        verbose_name_plural = "perekrut"
        ordering = ["nama"]
        constraints = [
            models.UniqueConstraint(fields=["periode", "sekolah_asal"], condition=models.Q(sekolah_asal__isnull=False),
                                    name="satu_pj_per_sekolah_asal_per_periode"),
            models.UniqueConstraint(fields=["periode", "user"], condition=models.Q(user__isnull=False),
                                    name="satu_perekrut_per_akun_per_periode"),
        ]

    def __str__(self):
        return self.nama

    def save(self, *args, **kwargs):
        if not self.kode_ref:
            kode = buat_kode_ref()
            while Perekrut.objects.filter(kode_ref=kode).exists():
                kode = buat_kode_ref()
            self.kode_ref = kode
        if not self.token_dashboard:
            self.token_dashboard = buat_token_dashboard()
        with transaction.atomic():
            super().save(*args, **kwargs)
            self._sinkron_sumber()

    def _sinkron_sumber(self):
        """Setiap perekrut punya satu Sumber jenis referensi agar terhitung di laporan per sumber."""
        nama = f"Referensi – {self.nama}"[:150]
        if self.sumber_id:
            Sumber.objects.filter(pk=self.sumber_id).update(nama=nama, is_aktif=self.is_aktif)
            return
        self.sumber = Sumber.objects.create(periode=self.periode, jenis=JenisSumber.REFERENSI, nama=nama,
                                            is_aktif=self.is_aktif)
        Perekrut.objects.filter(pk=self.pk).update(sumber=self.sumber)

    def ganti_token(self):
        self.token_dashboard = buat_token_dashboard()
        Perekrut.objects.filter(pk=self.pk).update(token_dashboard=self.token_dashboard)

    @property
    def path_minat(self):
        return reverse("publik:minat", kwargs={"slug": self.sekolah.slug}) + f"?ref={self.kode_ref}"

    @property
    def path_daftar(self):
        return reverse("publik:daftar", kwargs={"slug": self.sekolah.slug}) + f"?ref={self.kode_ref}"

    @property
    def path_dashboard(self):
        return reverse("publik:perekrut_dashboard", kwargs={"slug": self.sekolah.slug, "token": self.token_dashboard})


class PendaftaranPerekrut(DataPeriodeMixin, SekolahScopedModel):
    """Pengajuan menjadi relawan/perekrut lewat formulir publik; Humas cukup menyetujui."""

    class Status(models.TextChoices):
        MENUNGGU = "menunggu", "Menunggu persetujuan"
        DISETUJUI = "disetujui", "Disetujui"
        DITOLAK = "ditolak", "Ditolak"

    periode = models.ForeignKey("sekolah.PeriodeRekrutmen", on_delete=models.CASCADE,
                                related_name="pendaftaran_perekrut", verbose_name="periode")
    nama = models.CharField("nama lengkap", max_length=150)
    kategori = models.CharField("kategori", max_length=20, choices=Perekrut.Kategori.choices,
                                default=Perekrut.Kategori.ALUMNI)
    no_wa = models.CharField("no. WhatsApp", max_length=20)
    keterangan = models.CharField("keterangan diri", max_length=200, blank=True,
                                  help_text="Mis. alumni RPL 2018, guru BK MTs X, wali santri kelas XI.")
    sekolah_asal = models.ForeignKey("promosi.SekolahAsal", on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="+", verbose_name="ingin menjadi PJ sekolah")
    alamat = models.CharField("desa/kecamatan", max_length=150, blank=True)
    username = models.CharField("username yang diminta", max_length=150)
    password_hash = models.CharField(max_length=128, editable=False)
    status = models.CharField("status", max_length=10, choices=Status.choices, default=Status.MENUNGGU)
    catatan_panitia = models.CharField("catatan panitia", max_length=200, blank=True)
    diproses_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                      related_name="+", verbose_name="diproses oleh")
    diproses_pada = models.DateTimeField("diproses pada", null=True, blank=True)
    perekrut = models.OneToOneField(Perekrut, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="pendaftaran", verbose_name="perekrut")

    class Meta:
        verbose_name = "pendaftaran perekrut"
        verbose_name_plural = "pendaftaran perekrut"
        ordering = ["status", "-created_at"]

    def __str__(self):
        return f"{self.nama} ({self.get_status_display()})"
