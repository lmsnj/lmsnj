"""
Kewajiban rekrut guru (mis. guru sertifikasi wajib membawa minimal N siswa).

Siswa hanya dihitung bila BUKTINYA SAH:
  - klaim milik guru tersebut sebagai perekrut langsung (bukan PJ sekolah),
  - sudah lulus SEMUA tahap persetujuan (status Disetujui/Dibayar; syarat pemicu & masa tunggu terpenuhi),
  - (bawaan) orang tua membenarkan lewat link WA / dicatat panitia.
Siswa yang masih diproses ditampilkan terpisah dan TIDAK mengurangi penggantian.
"""
from dataclasses import dataclass, field

from django.contrib.auth import get_user_model

from .models import Dasar, KlaimInsentif, StatusKlaim

SAH = {StatusKlaim.DISETUJUI, StatusKlaim.DIBAYAR}
LABEL_PEMICU = {"mendaftar": "mengirim formulir pendaftaran", "diterima": "diterima", "daftar_ulang": "daftar ulang"}
PROSES = {StatusKlaim.MENUNGGU_SYARAT, StatusKlaim.SIAP}


def hitung_penggantian(skema, n_sah):
    if not skema or not skema.kewajiban_aktif:
        return 0
    if n_sah <= 0:
        return skema.kewajiban_denda_nol
    kurang = max(skema.kewajiban_target - n_sah, 0)
    return kurang * skema.kewajiban_denda_per_siswa


def klaim_sah(skema, klaim):
    if klaim.dasar != Dasar.PEREKRUT or klaim.status not in SAH:
        return False
    return not skema.kewajiban_butuh_konfirmasi or klaim.konfirmasi == KlaimInsentif.Konfirmasi.YA


def guru_wajib(sekolah):
    User = get_user_model()
    return (User.objects.filter(is_active=True, profil__sekolah=sekolah, profil__wajib_rekrut=True)
            .select_related("profil").order_by("first_name", "username"))


def siapkan_perekrut_guru(periode):
    """Pastikan setiap guru wajib rekrut & akun berperan Perekrut punya data Perekrut (link/QR) di periode ini."""
    from django.db.models import Q

    from apps.akun.models import Peran
    from apps.referensi.models import Perekrut

    User = get_user_model()
    dibuat = 0
    akun = User.objects.filter(is_active=True, profil__sekolah=periode.sekolah).filter(
        Q(profil__wajib_rekrut=True) | Q(profil__peran=Peran.PEREKRUT)).select_related("profil")
    for u in akun:
        if not Perekrut.objects.filter(periode=periode, user=u).exists():
            kategori = Perekrut.Kategori.GURU if u.profil.wajib_rekrut else Perekrut.Kategori.LAINNYA
            Perekrut.objects.create(periode=periode, user=u, nama=(u.get_full_name() or u.username)[:150],
                                    kategori=kategori, no_wa=u.profil.no_wa)
            dibuat += 1
    return dibuat


@dataclass
class BarisKewajiban:
    user: object
    perekrut: object
    sah: list = field(default_factory=list)
    proses: list = field(default_factory=list)
    tidak_sah: list = field(default_factory=list)  # disetujui tapi belum dibenarkan orang tua, ditolak, batal
    target: int = 0
    penggantian: int = 0
    penggantian_jika_lancar: int = 0  # bila SEMUA siswa yang masih diproses akhirnya sah

    @property
    def n_proses(self):
        return len(self.proses)

    @property
    def n_tercatat(self):
        return self.n_sah + self.n_proses

    @property
    def kurang_jika_lancar(self):
        return max(self.target - self.n_tercatat, 0)

    @property
    def n_sah(self):
        return len(self.sah)

    @property
    def kurang(self):
        return max(self.target - self.n_sah, 0)

    @property
    def terpenuhi(self):
        return self.n_sah >= self.target

    @property
    def persen(self):
        return min(100, round(self.n_sah * 100 / self.target)) if self.target else 100


def rekap_kewajiban(periode, skema, user=None):
    from apps.referensi.models import Perekrut

    hasil = []
    daftar = guru_wajib(periode.sekolah)
    if user is not None:
        daftar = daftar.filter(pk=user.pk)
    for u in daftar:
        prk = Perekrut.objects.filter(periode=periode, user=u).first()
        baris = BarisKewajiban(u, prk, target=skema.kewajiban_target if skema else 0)
        if prk:
            for k in KlaimInsentif.objects.filter(perekrut=prk).select_related("calon").order_by("-tgl_pemicu"):
                if klaim_sah(skema, k):
                    baris.sah.append(k)
                elif k.dasar == Dasar.PEREKRUT and k.status in PROSES:
                    baris.proses.append(k)
                elif k.dasar == Dasar.PEREKRUT:
                    baris.tidak_sah.append(k)
        baris.penggantian = hitung_penggantian(skema, baris.n_sah)
        baris.penggantian_jika_lancar = hitung_penggantian(skema, baris.n_sah + baris.n_proses)
        hasil.append(baris)
    return hasil


def alasan_belum_sah(skema, klaim):
    if klaim.status in (StatusKlaim.BATAL, StatusKlaim.DITOLAK):
        return klaim.get_status_display()
    if klaim.status == StatusKlaim.MENUNGGU_SYARAT:
        return f"Belum {LABEL_PEMICU.get(skema.pemicu, 'memenuhi syarat')}, belum dihitung"
    if klaim.status == StatusKlaim.SIAP:
        return "Menunggu persetujuan"
    if skema.kewajiban_butuh_konfirmasi and klaim.konfirmasi != KlaimInsentif.Konfirmasi.YA:
        return "Disetujui, tetapi belum dibenarkan orang tua"
    return ""
