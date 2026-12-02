"""Logika bersama penyimpanan calon dari halaman publik (minat, acara, absensi)."""
from apps.promosi.models import Sumber

from .models import Calon, RiwayatFollowUp, hanya_angka


def cari_sumber(sekolah, periode, kode):
    if not kode:
        return None
    return Sumber.objects.filter(sekolah=sekolah, periode=periode, kode_unik=kode.strip().lower(), is_aktif=True).first()


def cari_perekrut(sekolah, periode, kode):
    from apps.referensi.models import Perekrut

    if not kode:
        return None
    return Perekrut.objects.filter(sekolah=sekolah, periode=periode, kode_ref=kode.strip().lower(),
                                   is_aktif=True).select_related("sumber").first()


def simpan_calon_publik(form, sekolah, periode, sumber=None, perekrut=None, keterangan="Mengisi form minat lagi",
                        kanal="link_minat"):
    """
    Simpan calon dari form publik yang valid (MinatForm). Bila sudah ada data
    dengan no. WA wali sama & nama mirip, data lama dipakai (tidak dobel).
    Sumber diambil dari `src`; bila kosong dan datang lewat link perekrut,
    memakai sumber milik perekrut. Mengembalikan (calon, dibuat_baru).
    """
    d = form.cleaned_data
    if sumber is None and perekrut is not None:
        sumber = perekrut.sumber
    nisn, nik = hanya_angka(d.get("nisn")), hanya_angka(d.get("nik"))
    sama = Calon.objects.cari_identitas(sekolah, periode, nisn, nik)
    dobel = [sama] if sama else Calon.objects.cari_duplikat(sekolah, periode, d["no_wa_wali"], d["nama"],
                                                            nisn=nisn, nik=nik)
    if dobel:
        calon = dobel[0]
        ubah = []
        if nisn and not calon.nisn:
            calon.nisn = nisn
            ubah.append("nisn")
        if nik and not calon.nik:
            calon.nik = nik
            ubah.append("nik")
        if sumber and not calon.sumber_id:
            calon.sumber = sumber
            ubah.append("sumber")
        if perekrut and not calon.perekrut_id:
            calon.perekrut = perekrut
            ubah.append("perekrut")
        if ubah:
            calon.save()
        RiwayatFollowUp.objects.create(
            calon=calon, metode=RiwayatFollowUp.Metode.SISTEM,
            hasil=keterangan + (f" (sumber: {sumber.nama})" if sumber else ""),
        )
        _jejak(calon, perekrut, kanal)
        return calon, False
    calon = form.save(commit=False)
    calon.sekolah = sekolah
    calon.periode = periode
    calon.sumber = sumber
    calon.perekrut = perekrut
    form.terapkan_sekolah_asal(sekolah, calon)
    _jejak(calon, perekrut, kanal)  # dicatat sebelum save agar klaim melihat jejak digital
    calon.save()
    return calon, True


def _jejak(calon, perekrut, kanal):
    """Bukti atribusi: calon datang lewat link/QR perekrut (dicatat walau calon sudah punya perekrut lain)."""
    if perekrut is None:
        return
    from apps.insentif.layanan import catat_jejak

    if calon.pk is None:
        calon._jejak_tertunda = {"perekrut": perekrut, "kanal": kanal, "keterangan": "Lewat link/QR perekrut"}
        return
    catat_jejak(calon, perekrut, kanal, keterangan="Lewat link/QR perekrut")
