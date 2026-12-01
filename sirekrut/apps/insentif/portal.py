"""
Portal perekrut (akun login sendiri): input siswa bawaan + kunci klaim.

Aturan kunci: satu siswa hanya boleh diklaim SATU perekrut. Siswa dikenali lewat NISN, atau
no. WA wali + nama mirip. Bila sudah diklaim orang lain, klaim ditolak (nama pengklaim tidak
dibuka). Pemindahan klaim hanya oleh Ketua Humas/Admin dan tercatat di jejak atribusi.
"""
import re

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.calon.forms import cocokkan_sekolah_asal
from apps.calon.models import Calon, nama_mirip
from apps.core.utils import normalisasi_wa

from .models import JejakReferensi

PESAN_SUDAH_DIKLAIM = ("Siswa ini sudah diklaim perekrut lain sejak {tgl}. Satu siswa hanya bisa diklaim satu orang. "
                       "Bila Anda yakin ini siswa bawaan Anda, hubungi Ketua Humas untuk diperiksa.")


def normalisasi_nisn(nisn):
    return re.sub(r"\D", "", nisn or "")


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


def cari_siswa_sama(sekolah, periode, nisn, nama, no_wa, asal_sekolah=""):
    """(calon_sama, calon_mirip_diklaim): sama = NISN atau WA wali + nama mirip; mirip = nama mirip dari
    sekolah asal yang sama yang sudah diklaim (kemungkinan siswa sama dengan nomor berbeda)."""
    qs = Calon.objects.filter(sekolah=sekolah, periode=periode)
    if nisn:
        sama = qs.filter(nisn=nisn).first()
        if sama:
            return sama, None
    dobel = Calon.objects.cari_duplikat(sekolah, periode, no_wa, nama)
    if dobel:
        return dobel[0], None
    asal = (asal_sekolah or "").strip().lower()
    if asal:
        for c in qs.filter(perekrut__isnull=False).select_related("sekolah_asal"):
            if (c.nama_sekolah_asal or "").strip().lower() == asal and nama_mirip(c.nama, nama):
                return None, c
    return None, None


@transaction.atomic
def tambah_siswa_bawaan(perekrut, d, user):
    """Simpan siswa bawaan perekrut. Mengembalikan (calon, "baru"|"diklaim"). ValidationError bila terkunci."""
    sekolah, periode = perekrut.sekolah, perekrut.periode
    nisn = normalisasi_nisn(d.get("nisn"))
    no_wa = normalisasi_wa(d["no_wa_wali"])
    sama, mirip = cari_siswa_sama(sekolah, periode, nisn, d["nama"], no_wa, d.get("asal_sekolah"))
    if mirip is not None and mirip.perekrut_id != perekrut.pk:
        raise ValidationError("Ada siswa dengan nama mirip dari sekolah yang sama yang sudah diklaim perekrut lain. "
                              "Hubungi Ketua Humas agar dicek apakah siswa yang sama.")
    jejak = {"perekrut": perekrut, "kanal": JejakReferensi.Kanal.INPUT_PEREKRUT, "petugas": user}
    if sama is not None:
        sama = Calon.objects.select_for_update().get(pk=sama.pk)
        if sama.perekrut_id == perekrut.pk:
            raise ValidationError("Siswa ini sudah tercatat sebagai bawaan Anda.")
        if sama.perekrut_id:
            raise ValidationError(PESAN_SUDAH_DIKLAIM.format(tgl=_waktu_klaim(sama)))
        # siswa sudah terdata (mis. dari kunjungan/brosur) tetapi belum diklaim siapa pun
        if not Calon.objects.filter(pk=sama.pk, perekrut__isnull=True).update(perekrut=perekrut):
            raise ValidationError(PESAN_SUDAH_DIKLAIM.format(tgl=timezone.localdate().strftime("%d/%m/%Y")))
        sama.refresh_from_db()
        if nisn and not sama.nisn:
            sama.nisn = nisn
        sama._jejak_tertunda = {**jejak, "keterangan": "Diklaim lewat akun perekrut (siswa sudah terdata sebelumnya)"}
        sama.save()
        return sama, "diklaim"
    calon = Calon(
        periode=periode, sekolah=sekolah, nama=d["nama"], nisn=nisn, jenis_kelamin=d["jenis_kelamin"],
        kelas=d.get("kelas") or "IX", jurusan_minat_1=d.get("jurusan_minat_1"), nama_wali=d.get("nama_wali", ""),
        no_wa_wali=no_wa, alamat_desa=d.get("alamat_desa", ""), kecamatan=d.get("kecamatan", ""),
        persetujuan_data=True, perekrut=perekrut, sumber=perekrut.sumber, catatan=d.get("catatan", ""),
    )
    calon.sekolah_asal, calon.sekolah_asal_lain = cocokkan_sekolah_asal(sekolah, d.get("asal_sekolah"))
    calon._jejak_tertunda = {**jejak, "keterangan": "Diinput perekrut lewat akunnya"}
    calon.save()
    return calon, "baru"
