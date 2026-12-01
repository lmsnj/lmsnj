"""
Insentif perekrut: skema nominal dinamis, klaim per siswa, bukti atribusi, dan pencairan.

Alur: calon punya perekrut → KlaimInsentif dibuat otomatis (Menunggu syarat) → siswa mencapai
pemicu (mis. daftar ulang) → Siap diverifikasi → Waka Humas memeriksa bukti & menyetujui →
dibayar lewat PencairanInsentif. Nominal dihitung ulang otomatis sampai klaim disetujui (dikunci).
"""
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import DataPeriodeMixin, SekolahScopedModel
from apps.pendaftaran.models import PenyimpananPrivat


class Pemicu(models.TextChoices):
    MENDAFTAR = "mendaftar", "Mendaftar (formulir pendaftaran terkirim)"
    DITERIMA = "diterima", "Diterima (lulus seleksi)"
    DAFTAR_ULANG = "daftar_ulang", "Daftar ulang (paling aman)"


class Dasar(models.TextChoices):
    PEREKRUT = "perekrut", "Diajak langsung (link/QR/dicatat panitia)"
    PJ_SEKOLAH = "pj_sekolah", "PJ sekolah asal (guru BK/kontak MTs/SMP)"


class KebijakanPJ(models.TextChoices):
    TANPA_PEREKRUT = "tanpa_perekrut", "PJ sekolah dapat bila siswa tidak dibawa perekrut lain"
    SELALU = "selalu", "PJ sekolah & perekrut sama-sama dapat"
    NONAKTIF = "nonaktif", "PJ sekolah tidak dihitung"


class SkemaInsentif(DataPeriodeMixin, SekolahScopedModel):
    periode = models.OneToOneField("sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="skema_insentif",
                                   verbose_name="periode")
    is_aktif = models.BooleanField("insentif aktif", default=True)
    pemicu = models.CharField("insentif dihitung saat siswa", max_length=20, choices=Pemicu.choices,
                              default=Pemicu.DAFTAR_ULANG)
    nominal_dasar = models.PositiveIntegerField(
        "nominal dasar per siswa (Rp)", default=0,
        help_text="Dipakai bila tidak ada aturan khusus yang cocok (jurusan/gelombang/kategori).")
    masa_tunggu_hari = models.PositiveSmallIntegerField(
        "masa tunggu (hari)", default=14,
        help_text="Klaim baru bisa disetujui sekian hari setelah pemicu tercapai, berjaga bila siswa mundur.")
    wajib_konfirmasi_wali = models.BooleanField(
        "wajib konfirmasi orang tua", default=True,
        help_text="Orang tua membenarkan lewat link WA bahwa anaknya diajak perekrut tersebut. "
                  "Tanpa konfirmasi, penyetuju wajib menulis alasan.")
    kategori_dikecualikan = models.JSONField(
        "kategori perekrut yang tidak mendapat insentif", default=list, blank=True,
        help_text="Mis. guru/karyawan yang memang bertugas promosi.")
    keterangan_publik = models.TextField("keterangan untuk perekrut", blank=True,
                                         help_text="Tampil di dashboard perekrut, mis. syarat & waktu pencairan.")
    kewajiban_aktif = models.BooleanField(
        "aktifkan kewajiban rekrut guru", default=False,
        help_text="Untuk akun tim yang ditandai 'wajib membawa siswa' (mis. guru sertifikasi).")
    kewajiban_target = models.PositiveSmallIntegerField("minimal siswa per guru", default=5)
    kewajiban_denda_per_siswa = models.PositiveIntegerField(
        "penggantian per siswa yang kurang (Rp)", default=200000)
    kewajiban_denda_nol = models.PositiveIntegerField(
        "penggantian bila tidak membawa sama sekali (Rp)", default=1000000)
    kewajiban_butuh_konfirmasi = models.BooleanField(
        "hanya hitung siswa yang dibenarkan orang tua", default=True,
        help_text="Siswa dihitung bila klaimnya lulus semua tahap persetujuan DAN orang tua membenarkan.")
    kebijakan_pj = models.CharField(
        "PJ sekolah asal", max_length=20, choices=KebijakanPJ.choices, default=KebijakanPJ.TANPA_PEREKRUT,
        help_text="Siswa dari MTs/SMP yang punya PJ otomatis dihitung untuk PJ tersebut.")

    class Meta:
        verbose_name = "skema insentif"
        verbose_name_plural = "skema insentif"
        permissions = [("setujui_klaim", "Dapat menyetujui/menolak klaim & mencatat pencairan insentif")]

    def __str__(self):
        return f"Skema insentif {self.periode}"


class AturanInsentif(SekolahScopedModel):
    """Nominal khusus. Aturan paling spesifik (paling banyak syarat cocok) yang dipakai."""

    skema = models.ForeignKey(SkemaInsentif, on_delete=models.CASCADE, related_name="aturan", verbose_name="skema")
    jurusan = models.ForeignKey("sekolah.Jurusan", on_delete=models.CASCADE, null=True, blank=True,
                                verbose_name="jurusan", help_text="Kosong = semua jurusan.")
    gelombang = models.ForeignKey("sekolah.Gelombang", on_delete=models.CASCADE, null=True, blank=True,
                                  verbose_name="gelombang", help_text="Kosong = semua gelombang.")
    kategori = models.CharField("kategori perekrut", max_length=20, blank=True,
                                help_text="Kosong = semua kategori.")
    dasar = models.CharField("dasar klaim", max_length=20, choices=Dasar.choices, blank=True,
                             help_text="Kosong = perekrut langsung maupun PJ sekolah.")
    nominal = models.PositiveIntegerField("nominal per siswa (Rp)")

    class Meta:
        verbose_name = "aturan insentif"
        verbose_name_plural = "aturan insentif"
        ordering = ["jurusan__kode", "gelombang__tgl_buka", "kategori"]

    def save(self, *args, **kwargs):
        self.sekolah_id = self.skema.sekolah_id
        super().save(*args, **kwargs)

    @property
    def tingkat_spesifik(self):
        return sum(bool(x) for x in (self.jurusan_id, self.gelombang_id, self.kategori, self.dasar))

    @property
    def label(self):
        from apps.referensi.models import Perekrut

        bagian = [self.jurusan.kode if self.jurusan_id else "", self.gelombang.nama if self.gelombang_id else "",
                  dict(Perekrut.Kategori.choices).get(self.kategori, "") if self.kategori else "",
                  "PJ sekolah" if self.dasar == Dasar.PJ_SEKOLAH else ("Perekrut langsung" if self.dasar else "")]
        return " · ".join(b for b in bagian if b) or "Semua"

    def __str__(self):
        return f"{self.label}: Rp{self.nominal:,}".replace(",", ".")


class BonusCapaian(SekolahScopedModel):
    class Jenis(models.TextChoices):
        PER_SISWA = "per_siswa", "Tambahan per siswa, mulai siswa ke-N"
        SEKALI = "sekali", "Bonus sekali saat mencapai N siswa"

    skema = models.ForeignKey(SkemaInsentif, on_delete=models.CASCADE, related_name="bonus", verbose_name="skema")
    jumlah_minimal = models.PositiveSmallIntegerField("N (siswa ke-)")
    jenis = models.CharField("jenis bonus", max_length=10, choices=Jenis.choices, default=Jenis.PER_SISWA)
    nominal = models.PositiveIntegerField("nominal (Rp)")

    class Meta:
        verbose_name = "bonus capaian"
        verbose_name_plural = "bonus capaian"
        ordering = ["jumlah_minimal"]

    def save(self, *args, **kwargs):
        self.sekolah_id = self.skema.sekolah_id
        super().save(*args, **kwargs)

    def __str__(self):
        rp = f"Rp{self.nominal:,}".replace(",", ".")
        if self.jenis == self.Jenis.PER_SISWA:
            return f"+{rp} per siswa mulai siswa ke-{self.jumlah_minimal}"
        return f"Bonus {rp} saat mencapai {self.jumlah_minimal} siswa"


class JejakReferensi(SekolahScopedModel):
    """Setiap kali calon tercatat bersama seorang perekrut (bukti atribusi, tidak pernah diubah)."""

    class Kanal(models.TextChoices):
        LINK_MINAT = "link_minat", "Mengisi form minat lewat link/QR perekrut"
        LINK_DAFTAR = "link_daftar", "Mendaftar online lewat link perekrut"
        ACARA = "acara", "Daftar acara lewat link perekrut"
        KOLEKTIF = "kolektif", "Pendaftaran kolektif yang dibawa perekrut"
        IMPOR = "impor", "Import data oleh panitia"
        MANUAL = "manual", "Dipilih manual oleh panitia"
        INPUT_PEREKRUT = "input_perekrut", "Diinput perekrut lewat akunnya"

    KANAL_DIGITAL = {Kanal.LINK_MINAT, Kanal.LINK_DAFTAR, Kanal.ACARA}

    calon = models.ForeignKey("calon.Calon", on_delete=models.CASCADE, related_name="jejak_referensi",
                              verbose_name="calon")
    perekrut = models.ForeignKey("referensi.Perekrut", on_delete=models.CASCADE, related_name="jejak",
                                 verbose_name="perekrut")
    kanal = models.CharField("kanal", max_length=20, choices=Kanal.choices)
    waktu = models.DateTimeField("waktu", default=timezone.now)
    petugas = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="+", verbose_name="petugas")
    keterangan = models.CharField("keterangan", max_length=200, blank=True)

    class Meta:
        verbose_name = "jejak referensi"
        verbose_name_plural = "jejak referensi"
        ordering = ["waktu", "pk"]

    def save(self, *args, **kwargs):
        self.sekolah_id = self.calon.sekolah_id
        super().save(*args, **kwargs)

    @property
    def is_digital(self):
        return self.kanal in self.KANAL_DIGITAL

    def __str__(self):
        return f"{self.calon} ← {self.perekrut} ({self.get_kanal_display()})"


def buat_token_konfirmasi():
    return secrets.token_urlsafe(18)


class StatusKlaim(models.TextChoices):
    MENUNGGU_SYARAT = "menunggu_syarat", "Menunggu syarat"
    SIAP = "siap", "Siap diverifikasi"
    DISETUJUI = "disetujui", "Disetujui (belum dibayar)"
    DIBAYAR = "dibayar", "Dibayar"
    DITOLAK = "ditolak", "Ditolak"
    BATAL = "batal", "Batal (siswa mundur)"


STATUS_TERKUNCI = {StatusKlaim.DISETUJUI, StatusKlaim.DIBAYAR}
STATUS_TERHITUNG = {StatusKlaim.SIAP, StatusKlaim.DISETUJUI, StatusKlaim.DIBAYAR}  # urutan bonus capaian


class KlaimInsentif(DataPeriodeMixin, SekolahScopedModel):
    class Konfirmasi(models.TextChoices):
        BELUM = "", "Belum dijawab"
        YA = "ya", "Ya, benar"
        TIDAK = "tidak", "Bukan"

    periode = models.ForeignKey("sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="klaim_insentif",
                                verbose_name="periode")
    calon = models.ForeignKey("calon.Calon", on_delete=models.CASCADE, related_name="klaim_insentif",
                              verbose_name="calon")
    perekrut = models.ForeignKey("referensi.Perekrut", on_delete=models.CASCADE, related_name="klaim",
                                 verbose_name="perekrut")
    dasar = models.CharField("dasar klaim", max_length=20, choices=Dasar.choices, default=Dasar.PEREKRUT)
    status = models.CharField("status", max_length=20, choices=StatusKlaim.choices,
                              default=StatusKlaim.MENUNGGU_SYARAT)
    tgl_pemicu = models.DateField("tanggal syarat tercapai", null=True, blank=True)
    nominal_dasar = models.PositiveIntegerField("nominal dasar", default=0)
    nominal_bonus = models.PositiveIntegerField("bonus", default=0)
    rincian = models.CharField("rincian perhitungan", max_length=300, blank=True)
    # konfirmasi orang tua (bukti independen dari pihak keluarga)
    token_konfirmasi = models.CharField(max_length=40, unique=True, default=buat_token_konfirmasi, editable=False)
    konfirmasi = models.CharField("konfirmasi orang tua", max_length=5, choices=Konfirmasi.choices, blank=True)
    konfirmasi_pada = models.DateTimeField("dijawab pada", null=True, blank=True)
    konfirmasi_catatan = models.CharField("catatan orang tua", max_length=200, blank=True)
    konfirmasi_dikirim_pada = models.DateTimeField("link konfirmasi dikirim", null=True, blank=True)
    # verifikasi
    diverifikasi_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                          related_name="+", verbose_name="diverifikasi oleh")
    diverifikasi_pada = models.DateTimeField("diverifikasi pada", null=True, blank=True)
    catatan_verifikasi = models.TextField("catatan verifikasi", blank=True)
    pencairan = models.ForeignKey("PencairanInsentif", on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name="klaim", verbose_name="pencairan")

    class Meta:
        verbose_name = "klaim insentif"
        verbose_name_plural = "klaim insentif"
        ordering = ["-tgl_pemicu", "-created_at"]
        constraints = [models.UniqueConstraint(fields=["calon", "perekrut"], name="klaim_unik_calon_perekrut")]

    def __str__(self):
        return f"{self.perekrut} → {self.calon}"

    @property
    def nominal(self):
        return self.nominal_dasar + self.nominal_bonus

    @property
    def is_terkunci(self):
        return self.status in STATUS_TERKUNCI


class TahapPersetujuan(SekolahScopedModel):
    """Alur persetujuan yang diatur sendiri. Tanpa tahap = cukup satu persetujuan dari Ketua Humas/Admin."""

    skema = models.ForeignKey(SkemaInsentif, on_delete=models.CASCADE, related_name="tahap", verbose_name="skema")
    urutan = models.PositiveSmallIntegerField("urutan", default=1)
    nama = models.CharField("nama tahap", max_length=80,
                            help_text="Mis. Verifikasi Waka Humas, Persetujuan Kepala Sekolah.")
    peran = models.CharField("peran yang boleh memutuskan", max_length=20, blank=True,
                             help_text="Kosong bila hanya orang tertentu.")
    pengguna = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="+",
                                      verbose_name="atau orang tertentu", help_text="Mis. Bendahara, Kajur tertentu.")
    nominal_minimal = models.PositiveIntegerField(
        "hanya bila nominal klaim minimal (Rp)", default=0,
        help_text="0 = selalu. Mis. Kepala Sekolah hanya untuk klaim mulai Rp500.000.")

    class Meta:
        verbose_name = "tahap persetujuan"
        verbose_name_plural = "tahap persetujuan"
        ordering = ["urutan", "pk"]

    def save(self, *args, **kwargs):
        self.sekolah_id = self.skema.sekolah_id
        super().save(*args, **kwargs)

    @property
    def label_peran(self):
        from apps.akun.models import Peran

        return dict(Peran.choices).get(self.peran, self.peran)

    def __str__(self):
        return f"{self.urutan}. {self.nama}"


class PersetujuanKlaim(SekolahScopedModel):
    """Jejak keputusan per tahap (tidak dihapus; dibuka kembali = aktif=False)."""

    class Keputusan(models.TextChoices):
        SETUJU = "setuju", "Setuju"
        TOLAK = "tolak", "Tolak"

    klaim = models.ForeignKey(KlaimInsentif, on_delete=models.CASCADE, related_name="persetujuan",
                              verbose_name="klaim")
    tahap = models.ForeignKey(TahapPersetujuan, on_delete=models.SET_NULL, null=True, blank=True, related_name="+",
                              verbose_name="tahap")
    nama_tahap = models.CharField("nama tahap", max_length=80)
    petugas = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+",
                                verbose_name="diputuskan oleh")
    keputusan = models.CharField("keputusan", max_length=10, choices=Keputusan.choices)
    catatan = models.TextField("catatan", blank=True)
    aktif = models.BooleanField("aktif", default=True)

    class Meta:
        verbose_name = "persetujuan klaim"
        verbose_name_plural = "persetujuan klaim"
        ordering = ["created_at", "pk"]

    def save(self, *args, **kwargs):
        self.sekolah_id = self.klaim.sekolah_id
        super().save(*args, **kwargs)


class BuktiKlaim(SekolahScopedModel):
    klaim = models.ForeignKey(KlaimInsentif, on_delete=models.CASCADE, related_name="bukti", verbose_name="klaim")
    file = models.FileField("berkas", upload_to="insentif/bukti/%Y/%m/", storage=PenyimpananPrivat())
    keterangan = models.CharField("keterangan", max_length=200, blank=True)
    dari_perekrut = models.BooleanField("diunggah perekrut", default=False)
    petugas = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="+", verbose_name="diunggah oleh")

    class Meta:
        verbose_name = "bukti klaim"
        verbose_name_plural = "bukti klaim"
        ordering = ["created_at"]

    def save(self, *args, **kwargs):
        self.sekolah_id = self.klaim.sekolah_id
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self.file.delete(save=False)
        return super().delete(*args, **kwargs)


class PencairanInsentif(DataPeriodeMixin, SekolahScopedModel):
    class Metode(models.TextChoices):
        TRANSFER = "transfer", "Transfer bank/e-wallet"
        TUNAI = "tunai", "Tunai (dengan tanda terima)"

    periode = models.ForeignKey("sekolah.PeriodeRekrutmen", on_delete=models.CASCADE, related_name="pencairan_insentif",
                                verbose_name="periode")
    perekrut = models.ForeignKey("referensi.Perekrut", on_delete=models.CASCADE, related_name="pencairan",
                                 verbose_name="perekrut")
    tanggal = models.DateField("tanggal", default=timezone.localdate)
    total = models.PositiveIntegerField("total (Rp)", default=0)
    metode = models.CharField("metode", max_length=10, choices=Metode.choices, default=Metode.TRANSFER)
    keterangan = models.CharField("keterangan", max_length=200, blank=True)
    bukti = models.FileField("bukti transfer/tanda terima", upload_to="insentif/pencairan/%Y/%m/",
                             storage=PenyimpananPrivat(), blank=True)
    petugas = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="+", verbose_name="dicatat oleh")

    class Meta:
        verbose_name = "pencairan insentif"
        verbose_name_plural = "pencairan insentif"
        ordering = ["-tanggal", "-pk"]

    def __str__(self):
        return f"{self.perekrut} · {self.tanggal:%d/%m/%Y} · Rp{self.total:,}".replace(",", ".")
