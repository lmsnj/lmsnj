"""
Portal perekrut (akun login sendiri): input siswa bawaan + kunci klaim.

Aturan kunci: satu siswa hanya boleh diklaim SATU perekrut. Siswa dikenali lewat NISN atau NIK
(penanda pasti), atau no. WA wali + nama mirip bila NISN/NIK tidak bisa dibandingkan. NISN/NIK yang
berbeda berarti siswa yang berbeda (mis. saudara kembar). Bila sudah diklaim orang lain, klaim ditolak (nama pengklaim tidak
dibuka). Pemindahan klaim hanya oleh Ketua Humas/Admin dan tercatat di jejak atribusi.
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.calon.forms import cocokkan_sekolah_asal
from apps.calon.models import STATUS_PENDAFTAR, Calon, RiwayatFollowUp, hanya_angka, identitas_beda, nama_mirip
from apps.core.utils import normalisasi_wa

from .models import STATUS_TERKUNCI, JejakReferensi, KlaimInsentif

PESAN_SUDAH_DIKLAIM = ("Siswa ini ({dasar} sama) sudah diklaim perekrut lain sejak {tgl}. Satu siswa hanya bisa "
                       "diklaim satu orang. Bila Anda yakin ini siswa bawaan Anda, hubungi Ketua Humas untuk diperiksa.")
KET_INPUT_BARU = "Diinput perekrut lewat akunnya"
KET_KLAIM_LAMA = "Diklaim lewat akun perekrut (siswa sudah terdata sebelumnya)"

normalisasi_nisn = hanya_angka


def perekrut_akun(user, periode):
    from apps.referensi.models import Perekrut

    from .kewajiban import siapkan_perekrut_guru

    if not user.is_authenticated:
        return None
    siapkan_perekrut_guru(periode)
    return Perekrut.objects.filter(periode=periode, user=user, is_aktif=True).first()


def _waktu_klaim(calon):
    j = JejakReferensi.objects.filter(calon=calon, perekrut_id=calon.perekrut_id).order_by("waktu").first()
    return timezone.localtime(j.waktu if j else calon.updated_at).strftime("%d/%m/%Y")


def dasar_cocok(calon, nisn="", nik=""):
    """Teks alasan dua data dianggap siswa yang sama (untuk pesan ke perekrut)."""
    if nisn and calon.nisn == nisn:
        return "NISN"
    if nik and calon.nik == nik:
        return "NIK"
    return "no. WA orang tua & nama"


def cari_siswa_sama(sekolah, periode, nisn, nama, no_wa, asal_sekolah="", nik=""):
    """(calon_sama, calon_mirip_diklaim): sama = NISN/NIK sama, atau WA wali + nama mirip (bila NISN/NIK tidak
    bertentangan); mirip = nama mirip dari sekolah asal yang sama yang sudah diklaim (kemungkinan siswa sama
    dengan nomor berbeda) dan NISN/NIK-nya tidak berbeda."""
    nisn, nik = hanya_angka(nisn), hanya_angka(nik)
    sama = Calon.objects.cari_identitas(sekolah, periode, nisn, nik)
    if sama:
        return sama, None
    dobel = Calon.objects.cari_duplikat(sekolah, periode, no_wa, nama, nisn=nisn, nik=nik)
    if dobel:
        return dobel[0], None
    asal = (asal_sekolah or "").strip().lower()
    if asal:
        qs = Calon.objects.filter(sekolah=sekolah, periode=periode, perekrut__isnull=False)
        for c in qs.select_related("sekolah_asal"):
            if ((c.nama_sekolah_asal or "").strip().lower() == asal and nama_mirip(c.nama, nama)
                    and not identitas_beda(c, nisn, nik)):
                return None, c
    return None, None


@transaction.atomic
def tambah_siswa_bawaan(perekrut, d, user):
    """Simpan siswa bawaan perekrut. Mengembalikan (calon, "baru"|"diklaim"). ValidationError bila terkunci."""
    sekolah, periode = perekrut.sekolah, perekrut.periode
    nisn, nik = hanya_angka(d.get("nisn")), hanya_angka(d.get("nik"))
    no_wa = normalisasi_wa(d["no_wa_wali"])
    sama, mirip = cari_siswa_sama(sekolah, periode, nisn, d["nama"], no_wa, d.get("asal_sekolah"), nik=nik)
    if mirip is not None and mirip.perekrut_id != perekrut.pk:
        raise ValidationError("Ada siswa dengan nama mirip dari sekolah yang sama yang sudah diklaim perekrut lain "
                              "(NISN/NIK-nya belum tercatat). Hubungi Ketua Humas agar dicek apakah siswa yang sama.")
    jejak = {"perekrut": perekrut, "kanal": JejakReferensi.Kanal.INPUT_PEREKRUT, "petugas": user}
    if sama is not None:
        sama = Calon.objects.select_for_update().get(pk=sama.pk)
        if sama.perekrut_id == perekrut.pk:
            raise ValidationError("Siswa ini sudah tercatat sebagai bawaan Anda.")
        dasar = dasar_cocok(sama, nisn, nik)
        if sama.perekrut_id:
            raise ValidationError(PESAN_SUDAH_DIKLAIM.format(dasar=dasar, tgl=_waktu_klaim(sama)))
        # siswa sudah terdata (mis. dari kunjungan/brosur) tetapi belum diklaim siapa pun
        if not Calon.objects.filter(pk=sama.pk, perekrut__isnull=True).update(perekrut=perekrut):
            raise ValidationError(PESAN_SUDAH_DIKLAIM.format(dasar=dasar,
                                                             tgl=timezone.localdate().strftime("%d/%m/%Y")))
        sama.refresh_from_db()
        if nisn and not sama.nisn:
            sama.nisn = nisn
        if nik and not sama.nik:
            sama.nik = nik
        sama._jejak_tertunda = {**jejak, "keterangan": KET_KLAIM_LAMA}
        sama.save()
        return sama, "diklaim"
    calon = Calon(
        periode=periode, sekolah=sekolah, nama=d["nama"], nisn=nisn, nik=nik, jenis_kelamin=d["jenis_kelamin"],
        kelas=d.get("kelas") or "IX", jurusan_minat_1=d.get("jurusan_minat_1"), nama_wali=d.get("nama_wali", ""),
        no_wa_wali=no_wa, alamat_desa=d.get("alamat_desa", ""), kecamatan=d.get("kecamatan", ""),
        persetujuan_data=True, perekrut=perekrut, sumber=perekrut.sumber, catatan=d.get("catatan", ""),
    )
    calon.sekolah_asal, calon.sekolah_asal_lain = cocokkan_sekolah_asal(sekolah, d.get("asal_sekolah"))
    calon._jejak_tertunda = {**jejak, "keterangan": KET_INPUT_BARU}
    calon.save()
    return calon, "baru"


# ----------------------------------------------------------------- hapus siswa salah input


def cara_hapus(perekrut, calon):
    """Apa yang terjadi bila perekrut menghapus siswa bawaannya: ("hapus" | "lepas" | None, keterangan).

    - "hapus": data dibuat perekrut ini sendiri dan belum diproses panitia -> dihapus total.
    - "lepas": siswa sudah terdata/diproses panitia -> data tetap ada, hanya klaim perekrut ini dilepas
      (siswa bisa diklaim perekrut yang benar).
    - None: klaim sudah disetujui/dibayar -> hanya Ketua Humas/Admin yang bisa mengubah.
    """
    if KlaimInsentif.objects.filter(calon=calon, perekrut=perekrut, status__in=STATUS_TERKUNCI).exists():
        return None, "Klaim siswa ini sudah disetujui panitia, jadi tidak bisa dihapus sendiri. Hubungi Ketua Humas."
    jejak = list(JejakReferensi.objects.filter(calon=calon).order_by("waktu", "pk"))
    input_sendiri = bool(jejak) and jejak[0].perekrut_id == perekrut.pk and (
        jejak[0].kanal == JejakReferensi.Kanal.INPUT_PEREKRUT and jejak[0].keterangan == KET_INPUT_BARU)
    sudah_diproses = (
        any(j.perekrut_id != perekrut.pk or j.kanal != JejakReferensi.Kanal.INPUT_PEREKRUT for j in jejak)
        or calon.status in STATUS_PENDAFTAR
        or calon.riwayat.exists()
        or hasattr(calon, "pendaftaran")
        or calon.acara_diikuti.exists()
    )
    if input_sendiri and not sudah_diproses:
        return "hapus", "Data siswa ini akan dihapus seluruhnya karena Anda sendiri yang memasukkannya."
    return "lepas", ("Siswa ini sudah terdata/diproses panitia, jadi datanya tetap disimpan. Klaim Anda atas siswa "
                     "ini dilepas sehingga tidak lagi terhitung sebagai bawaan Anda.")


@transaction.atomic
def hapus_siswa_bawaan(perekrut, calon, user, alasan=""):
    """Perekrut menghapus siswa yang salah input. Mengembalikan "hapus"/"lepas"; ValidationError bila terkunci."""
    from .layanan import hitung_ulang_perekrut

    calon = Calon.objects.select_for_update().get(pk=calon.pk, perekrut=perekrut)
    cara, ket = cara_hapus(perekrut, calon)
    if cara is None:
        raise ValidationError(ket)
    if cara == "hapus":
        calon.delete()  # klaim & jejak ikut terhapus
        hitung_ulang_perekrut(perekrut)  # urutan bonus capaian ikut menyesuaikan
        return cara
    calon.perekrut = None
    calon.save()  # sinyal -> klaim perekrut ini menjadi "batal"
    RiwayatFollowUp.objects.create(
        calon=calon, petugas=user, metode=RiwayatFollowUp.Metode.SISTEM,
        hasil=f"Klaim dilepas oleh perekrut {perekrut} (salah input)"[:200], catatan=alasan,
    )
    return cara
