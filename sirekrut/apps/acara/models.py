"""Acara untuk siswa MTs/SMP: pelatihan, lomba, open house (SPEC bag. 7.6)."""
import secrets

from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone

from apps.core.choices import JenisSumber
from apps.core.models import DataPeriodeMixin, SekolahScopedModel
from apps.promosi.models import Sumber


class Acara(DataPeriodeMixin, SekolahScopedModel):
    class Jenis(models.TextChoices):
        PELATIHAN = "pelatihan", "Pelatihan"
        LOMBA = "lomba", "Lomba"
        OPEN_HOUSE = "open_house", "Open house"
        KUNJUNGAN_BALIK = "kunjungan_balik", "Kunjungan balik"
        LAINNYA = "lainnya", "Lainnya"

    periode = models.ForeignKey("sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="acara_set",
                                verbose_name="periode")
    nama = models.CharField("nama acara", max_length=150,
                            help_text='Contoh: "Pelatihan Desain Grafis untuk Siswa MTs"')
    jenis = models.CharField("jenis", max_length=20, choices=Jenis.choices, default=Jenis.PELATIHAN)
    deskripsi = models.TextField("deskripsi", blank=True)
    tanggal = models.DateField("tanggal")
    jam_mulai = models.TimeField("jam mulai", null=True, blank=True)
    lokasi = models.CharField("lokasi", max_length=200, blank=True)
    kuota_peserta = models.PositiveIntegerField("kuota peserta", default=0, help_text="0 = tanpa batas.")
    poster = models.ImageField("poster", upload_to="acara/poster/", blank=True)
    is_publik = models.BooleanField("tampil & bisa didaftar publik", default=True)
    sumber = models.OneToOneField(Sumber, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                  related_name="acara", verbose_name="sumber")
    token_absensi = models.CharField("token absensi", max_length=64, unique=True, editable=False)

    class Meta:
        verbose_name = "acara"
        verbose_name_plural = "acara"
        ordering = ["-tanggal", "-jam_mulai"]

    def __str__(self):
        return self.nama

    def save(self, *args, **kwargs):
        if not self.token_absensi:
            self.token_absensi = secrets.token_urlsafe(16)
        with transaction.atomic():
            super().save(*args, **kwargs)
            self._sinkron_sumber()

    def _sinkron_sumber(self):
        """SPEC: setiap acara otomatis membuat Sumber jenis `acara`."""
        data = {"nama": self.nama, "tanggal": self.tanggal}
        if self.sumber_id:
            Sumber.objects.filter(pk=self.sumber_id).update(**data)
            return
        self.sumber = Sumber.objects.create(periode=self.periode, jenis=JenisSumber.ACARA, **data)
        Acara.objects.filter(pk=self.pk).update(sumber=self.sumber)

    @property
    def jumlah_peserta(self):
        return self.peserta.count()

    @property
    def sisa_kuota(self):
        return max(self.kuota_peserta - self.jumlah_peserta, 0) if self.kuota_peserta else None

    @property
    def is_penuh(self):
        return bool(self.kuota_peserta) and self.jumlah_peserta >= self.kuota_peserta

    @property
    def sudah_lewat(self):
        return self.tanggal < timezone.localdate()

    @property
    def pendaftaran_dibuka(self):
        return self.is_publik and not self.sudah_lewat and not self.is_penuh

    @property
    def path_daftar(self):
        return reverse("publik:acara_daftar", kwargs={"slug": self.sekolah.slug, "pk": self.pk})

    @property
    def path_absensi(self):
        return reverse("publik:acara_hadir", kwargs={"slug": self.sekolah.slug, "pk": self.pk,
                                                      "token": self.token_absensi})


class PesertaAcara(SekolahScopedModel):
    acara = models.ForeignKey(Acara, on_delete=models.CASCADE, related_name="peserta", verbose_name="acara")
    calon = models.ForeignKey("calon.Calon", on_delete=models.CASCADE, related_name="acara_diikuti",
                              verbose_name="calon")
    hadir = models.BooleanField("hadir", default=False)
    waktu_hadir = models.DateTimeField("waktu hadir", null=True, blank=True)
    wa_terima_kasih_pada = models.DateTimeField("WA terima kasih dikirim", null=True, blank=True)

    class Meta:
        verbose_name = "peserta acara"
        verbose_name_plural = "peserta acara"
        ordering = ["calon__nama"]
        constraints = [models.UniqueConstraint(fields=["acara", "calon"], name="peserta_unik_per_acara")]

    def __str__(self):
        return f"{self.calon} @ {self.acara}"

    def save(self, *args, **kwargs):
        self.sekolah_id = self.acara.sekolah_id
        super().save(*args, **kwargs)
