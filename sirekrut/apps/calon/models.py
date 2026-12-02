"""Data calon murid (lead) & riwayat follow-up (SPEC bag. 7.4)."""
import datetime
import re
from difflib import SequenceMatcher

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import DataPeriodeMixin, SekolahScopedModel
from apps.core.utils import normalisasi_wa

HARI_BELUM_DIHUBUNGI = 3
AMBANG_NAMA_MIRIP = 0.8


class StatusCalon(models.TextChoices):
    BARU = "baru", "Baru"
    DIHUBUNGI = "dihubungi", "Dihubungi"
    TERTARIK = "tertarik", "Tertarik"
    MENDAFTAR = "mendaftar", "Mendaftar"
    DAFTAR_ULANG = "daftar_ulang", "Daftar ulang"
    TIDAK_TERTARIK = "tidak_tertarik", "Tidak tertarik"
    TIDAK_BISA_DIHUBUNGI = "tidak_bisa_dihubungi", "Tidak bisa dihubungi"


# Status yang tidak perlu di-follow-up lagi
STATUS_AKHIR = {StatusCalon.DAFTAR_ULANG, StatusCalon.TIDAK_TERTARIK}
# Status yang dihitung sebagai "pendaftar"
STATUS_PENDAFTAR = {StatusCalon.MENDAFTAR, StatusCalon.DAFTAR_ULANG}


def normalisasi_nama(nama):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z ]", "", (nama or "").lower())).strip()


def hanya_angka(v):
    """NISN/NIK: buang spasi, titik, dsb."""
    return re.sub(r"\D", "", v or "")


def identitas_beda(calon, nisn="", nik=""):
    """True bila NISN/NIK bisa dibandingkan dan BERBEDA → pasti dua siswa yang berbeda
    (mis. saudara kembar dengan no. WA wali sama dan nama mirip)."""
    return bool((nisn and calon.nisn and nisn != calon.nisn) or (nik and calon.nik and nik != calon.nik))


def nama_mirip(a, b):
    a, b = normalisasi_nama(a), normalisasi_nama(b)
    if not a or not b:
        return False
    if a == b or a in b or b in a:
        return True
    return SequenceMatcher(None, a, b).ratio() >= AMBANG_NAMA_MIRIP


class CalonQuerySet(models.QuerySet):
    def for_sekolah(self, sekolah):
        if sekolah is None:
            return self.none()
        return self.filter(sekolah=sekolah)

    def perlu_followup_hari_ini(self, hari_ini=None):
        hari_ini = hari_ini or timezone.localdate()
        return self.filter(tgl_followup_berikutnya__lte=hari_ini).exclude(status__in=STATUS_AKHIR)

    def belum_dihubungi_lama(self, hari=HARI_BELUM_DIHUBUNGI):
        batas = timezone.now() - datetime.timedelta(days=hari)
        return self.filter(status=StatusCalon.BARU, created_at__lt=batas)

    def cari_identitas(self, sekolah, periode, nisn="", nik="", kecuali_pk=None):
        """Calon dengan NISN atau NIK yang sama (penanda pasti siswa yang sama)."""
        nisn, nik = hanya_angka(nisn), hanya_angka(nik)
        kondisi = models.Q()
        if nisn:
            kondisi |= models.Q(nisn=nisn)
        if nik:
            kondisi |= models.Q(nik=nik)
        if not kondisi:
            return None
        qs = self.filter(kondisi, sekolah=sekolah, periode=periode)
        if kecuali_pk:
            qs = qs.exclude(pk=kecuali_pk)
        return qs.select_related("perekrut").first()

    def cari_duplikat(self, sekolah, periode, no_wa_wali, nama, kecuali_pk=None, nisn="", nik=""):
        """Calon dengan no. WA wali sama DAN nama mirip (saudara kandung tidak dianggap dobel).
        Bila NISN/NIK diketahui di kedua data dan berbeda, dianggap siswa lain."""
        no = normalisasi_wa(no_wa_wali)
        if not no:
            return []
        qs = self.filter(sekolah=sekolah, periode=periode, no_wa_wali=no)
        if kecuali_pk:
            qs = qs.exclude(pk=kecuali_pk)
        nisn, nik = hanya_angka(nisn), hanya_angka(nik)
        return [c for c in qs if nama_mirip(c.nama, nama) and not identitas_beda(c, nisn, nik)]


class Calon(DataPeriodeMixin, SekolahScopedModel):
    class JenisKelamin(models.TextChoices):
        L = "L", "Laki-laki (putra)"
        P = "P", "Perempuan (putri)"

    periode = models.ForeignKey("sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="calon_set",
                                verbose_name="periode")
    sumber = models.ForeignKey("promosi.Sumber", on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="calon_set", verbose_name="sumber")
    perekrut = models.ForeignKey("referensi.Perekrut", on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="calon_set", verbose_name="perekrut")
    nama = models.CharField("nama calon", max_length=150)
    nisn = models.CharField("NISN", max_length=10, blank=True, db_index=True,
                            help_text="Dipakai untuk mencegah satu siswa tercatat dua kali.")
    nik = models.CharField("NIK", max_length=16, blank=True, db_index=True,
                           help_text="Nomor Induk Kependudukan (di KK). Pengganti NISN untuk mengenali siswa yang sama.")
    jenis_kelamin = models.CharField("jenis kelamin", max_length=1, choices=JenisKelamin.choices)
    sekolah_asal = models.ForeignKey("promosi.SekolahAsal", on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="calon_set", verbose_name="sekolah asal")
    sekolah_asal_lain = models.CharField("sekolah asal (lainnya)", max_length=150, blank=True)
    kelas = models.CharField("kelas", max_length=10, default="IX", blank=True)
    jurusan_minat_1 = models.ForeignKey("sekolah.Jurusan", on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name="+", verbose_name="jurusan minat 1")
    jurusan_minat_2 = models.ForeignKey("sekolah.Jurusan", on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name="+", verbose_name="jurusan minat 2")
    nama_wali = models.CharField("nama orang tua/wali", max_length=150, blank=True)
    no_wa_wali = models.CharField("no. WA orang tua/wali", max_length=20)
    no_wa_siswa = models.CharField("no. WA siswa", max_length=20, blank=True)
    alamat_desa = models.CharField("desa/kelurahan", max_length=100, blank=True)
    kecamatan = models.CharField("kecamatan", max_length=100, blank=True)
    kabupaten = models.CharField("kabupaten/kota", max_length=100, blank=True)
    status = models.CharField("status", max_length=25, choices=StatusCalon.choices, default=StatusCalon.BARU)
    petugas_followup = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                         related_name="calon_followup", verbose_name="petugas follow-up")
    tgl_followup_berikutnya = models.DateField("follow-up berikutnya", null=True, blank=True)
    catatan = models.TextField("catatan", blank=True)
    persetujuan_data = models.BooleanField("persetujuan orang tua/wali", default=False)

    objects = CalonQuerySet.as_manager()

    class Meta:
        verbose_name = "calon murid"
        verbose_name_plural = "calon murid"
        ordering = ["-created_at"]
        permissions = [
            ("import_calon", "Dapat mengimpor calon dari Excel"),
            ("export_calon", "Dapat mengekspor calon ke Excel"),
            ("lihat_laporan", "Dapat melihat & mengekspor laporan rekrutmen"),
        ]
        indexes = [models.Index(fields=["sekolah", "periode", "no_wa_wali"])]

    def __str__(self):
        return self.nama

    def save(self, *args, **kwargs):
        self.no_wa_wali = normalisasi_wa(self.no_wa_wali)
        self.no_wa_siswa = normalisasi_wa(self.no_wa_siswa)
        self.nisn = hanya_angka(self.nisn)
        self.nik = hanya_angka(self.nik)
        super().save(*args, **kwargs)

    @property
    def nama_sekolah_asal(self):
        return self.sekolah_asal.nama if self.sekolah_asal_id else self.sekolah_asal_lain

    @property
    def nama_depan(self):
        return (self.nama or "").split(" ")[0]

    @property
    def is_belum_dihubungi_lama(self):
        return self.status == StatusCalon.BARU and self.created_at and (
            timezone.now() - self.created_at > datetime.timedelta(days=HARI_BELUM_DIHUBUNGI)
        )

    @property
    def is_followup_jatuh_tempo(self):
        return bool(
            self.tgl_followup_berikutnya and self.tgl_followup_berikutnya <= timezone.localdate()
            and self.status not in STATUS_AKHIR
        )


class RiwayatFollowUp(SekolahScopedModel):
    """Catatan setiap kontak & perubahan status (sekaligus jejak audit)."""

    class Metode(models.TextChoices):
        WA = "wa", "WhatsApp"
        TELEPON = "telepon", "Telepon"
        KUNJUNGAN_RUMAH = "kunjungan_rumah", "Kunjungan rumah"
        TATAP_MUKA = "tatap_muka", "Tatap muka"
        UBAH_STATUS = "ubah_status", "Ubah status"
        SISTEM = "sistem", "Sistem"

    calon = models.ForeignKey(Calon, on_delete=models.CASCADE, related_name="riwayat", verbose_name="calon")
    tanggal = models.DateTimeField("waktu", default=timezone.now)
    petugas = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="+", verbose_name="petugas")
    metode = models.CharField("metode", max_length=20, choices=Metode.choices, default=Metode.WA)
    hasil = models.CharField("hasil singkat", max_length=200, blank=True)
    catatan = models.TextField("catatan", blank=True)
    status_lama = models.CharField("status lama", max_length=25, choices=StatusCalon.choices, blank=True)
    status_baru = models.CharField("status baru", max_length=25, choices=StatusCalon.choices, blank=True)

    class Meta:
        verbose_name = "riwayat follow-up"
        verbose_name_plural = "riwayat follow-up"
        ordering = ["-tanggal", "-pk"]

    def __str__(self):
        return f"{self.calon} – {self.get_metode_display()} ({self.tanggal:%d/%m/%Y})"

    def save(self, *args, **kwargs):
        self.sekolah_id = self.calon.sekolah_id
        super().save(*args, **kwargs)


def ubah_status_calon(calon, status_baru, petugas=None, metode=RiwayatFollowUp.Metode.UBAH_STATUS, hasil="",
                      catatan="", tgl_followup_berikutnya=None):
    """Satu-satunya jalur resmi mengubah status: selalu tercatat di riwayat (audit)."""
    status_lama = calon.status
    if status_baru:
        calon.status = status_baru
    if tgl_followup_berikutnya is not None:
        calon.tgl_followup_berikutnya = tgl_followup_berikutnya
    if petugas and not calon.petugas_followup_id:
        calon.petugas_followup = petugas
    calon.save()
    return RiwayatFollowUp.objects.create(
        calon=calon, petugas=petugas, metode=metode, hasil=hasil, catatan=catatan,
        status_lama=status_lama if status_baru and status_baru != status_lama else "",
        status_baru=status_baru if status_baru and status_baru != status_lama else "",
    )
