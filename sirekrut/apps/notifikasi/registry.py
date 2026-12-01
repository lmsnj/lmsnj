"""
Registry jenis pesan WA yang bisa dikirim dari panel. Setiap jenis mendefinisikan
model, izin, dan cara menyusun (nomor, isi, kode). Dipakai oleh tombol {% tombol_wa %},
view buka (mode link) & kirim (mode gateway), serta pengingat otomatis.
"""
from dataclasses import dataclass
from typing import Callable

from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from apps.core.utils import url_situs

from .wa import isi_template


def _link_sekolah(sekolah, request):
    return url_situs(reverse("publik:halaman_sekolah", args=[sekolah.slug]), request)


def _link_cek(sekolah, request):
    return url_situs(reverse("publik:cek_status", args=[sekolah.slug]), request)


def _nama_user(u):
    return u.get_full_name() or u.get_username()


# ---------------------------------------------------------------- penyusun pesan


def pesan_followup(calon, request=None):
    jurusan = f" di jurusan {calon.jurusan_minat_1.nama}" if calon.jurusan_minat_1_id else ""
    return isi_template(calon.sekolah, "followup", nama=calon.nama, wali=calon.nama_wali, jurusan=jurusan,
                        link=_link_sekolah(calon.sekolah, request))


def pesan_sambutan_minat(calon, request=None):
    jurusan = f" ({calon.jurusan_minat_1.nama})" if calon.jurusan_minat_1_id else ""
    return isi_template(calon.sekolah, "sambutan_minat", nama=calon.nama, wali=calon.nama_wali, jurusan=jurusan,
                        link=_link_sekolah(calon.sekolah, request))


KODE_STATUS_PENDAFTARAN = {
    "menunggu_verifikasi": "konfirmasi_daftar",
    "terverifikasi": "berkas_terverifikasi",
    "diterima": "hasil_seleksi",
    "daftar_ulang": "daftar_ulang_tercatat",
    "ditolak": "hasil_ditolak",
    "mengundurkan_diri": "mengundurkan_diri",
}


def pesan_pendaftaran(p, kode, request=None, **ekstra):
    jurusan = f" jurusan {p.jurusan_diterima.nama}" if p.jurusan_diterima_id else ""
    tanggal = date_format(p.tgl_daftar_ulang, "DATE_FORMAT") if p.tgl_daftar_ulang else ""
    return isi_template(p.sekolah, kode, nama=p.nama_lengkap, no_pendaftaran=p.no_pendaftaran, jurusan=jurusan,
                        tanggal=tanggal, link=_link_cek(p.sekolah, request), **ekstra)


def pesan_berkas_perbaikan(p, request=None):
    daftar = [f"{b.get_jenis_display()}{' (' + b.catatan + ')' if b.catatan else ''}"
              for b in p.berkas.filter(status_verifikasi="ditolak")]
    if not daftar:
        return ""
    return pesan_pendaftaran(p, "berkas_perbaikan", request, daftar_berkas=", ".join(daftar))


def keadaan_tugas(t):
    if t.indikator == "terlambat":
        return f"sudah lewat tenggat {t.hari_terlambat} hari"
    if t.sisa_hari == 0:
        return "tenggatnya hari ini"
    if t.sisa_hari is not None:
        return f"tenggat {t.sisa_hari} hari lagi"
    return "tanpa tenggat"


def pesan_pengingat_tugas(t, request=None):
    nama = _nama_user(t.penanggung_jawab) if t.penanggung_jawab_id else ""
    return isi_template(t.sekolah, "pengingat_tugas", nama=nama, tugas=t.judul,
                        tenggat=date_format(t.tgl_tenggat, "DATE_FORMAT") if t.tgl_tenggat else "-",
                        keadaan=keadaan_tugas(t), status=t.get_status_display())


def pesan_terima_kasih_acara(peserta, request=None):
    c = peserta.calon
    return isi_template(c.sekolah, "terima_kasih_acara", nama=c.nama_depan, acara=peserta.acara.nama,
                        link=_link_sekolah(c.sekolah, request))


def pesan_undangan_perekrut(perekrut, request=None):
    isi = isi_template(perekrut.sekolah, "undangan_perekrut", nama=perekrut.nama,
                       link=url_situs(perekrut.path_minat, request),
                       link_dashboard=url_situs(perekrut.path_dashboard, request))
    if perekrut.user_id and isi:
        # info login ditambahkan otomatis (template lama yang sudah diubah sekolah tetap berlaku); sandi tidak dikirim
        isi += ("\n\n" f"Untuk memasukkan siswa bawaan sendiri, masuk di {url_situs(reverse('akun:masuk'), request)} "
                f"dengan username: {perekrut.user.username} (sandi diberikan terpisah oleh panitia).")
    return isi


# ---------------------------------------------------------------- registry


@dataclass
class JenisWA:
    model_path: str
    izin: tuple
    susun: Callable  # (obj, request) -> (nomor, isi, kode)
    setelah: Callable = None  # (obj, request, log) dipanggil setelah dibuka/diantrikan
    label: str = "Kirim WA"

    @property
    def model(self):
        from django.apps import apps

        return apps.get_model(self.model_path)


def _setelah_terima_kasih(peserta, request, log):
    from apps.calon.models import RiwayatFollowUp

    if not peserta.wa_terima_kasih_pada:
        peserta.wa_terima_kasih_pada = timezone.now()
        peserta.save(update_fields=["wa_terima_kasih_pada", "updated_at"])
        RiwayatFollowUp.objects.create(calon=peserta.calon, petugas=request.user if request else None,
                                       metode=RiwayatFollowUp.Metode.WA,
                                       hasil=f"WA terima kasih & ajakan daftar setelah {peserta.acara.nama}")


JENIS = {
    "calon_followup": JenisWA(
        "calon.Calon", ("calon.change_calon",),
        lambda c, r: (c.no_wa_wali, pesan_followup(c, r), "followup"), label="Kirim WA ke wali"),
    "pendaftaran_status": JenisWA(
        "pendaftaran.Pendaftaran", ("pendaftaran.change_pendaftaran",),
        lambda p, r: (p.no_wa_utama,
                      pesan_pendaftaran(p, KODE_STATUS_PENDAFTARAN[p.status], r) if p.status in KODE_STATUS_PENDAFTARAN
                      else "", KODE_STATUS_PENDAFTARAN.get(p.status, "")), label="Kirim WA hasil"),
    "pendaftaran_berkas": JenisWA(
        "pendaftaran.Pendaftaran", ("pendaftaran.change_pendaftaran",),
        lambda p, r: (p.no_wa_utama, pesan_berkas_perbaikan(p, r), "berkas_perbaikan"), label="WA minta perbaikan"),
    "pendaftaran_daftar_ulang": JenisWA(
        "pendaftaran.Pendaftaran", ("pendaftaran.change_pendaftaran",),
        lambda p, r: (p.no_wa_utama, pesan_pendaftaran(p, "pengingat_daftar_ulang", r), "pengingat_daftar_ulang"),
        label="Ingatkan daftar ulang"),
    "tugas_pengingat": JenisWA(
        "rencana.Tugas", ("rencana.change_tugas",),
        lambda t, r: (getattr(getattr(t.penanggung_jawab, "profil", None), "no_wa", "") if t.penanggung_jawab_id
                      else "", pesan_pengingat_tugas(t, r), "pengingat_tugas"), label="Ingatkan via WA"),
    "peserta_terima_kasih": JenisWA(
        "acara.PesertaAcara", ("acara.change_pesertaacara", "calon.add_riwayatfollowup"),
        lambda p, r: (p.calon.no_wa_wali, pesan_terima_kasih_acara(p, r), "terima_kasih_acara"),
        setelah=_setelah_terima_kasih, label="Kirim"),
    "perekrut_undangan": JenisWA(
        "referensi.Perekrut", ("referensi.change_perekrut",),
        lambda p, r: (p.no_wa, pesan_undangan_perekrut(p, r), "undangan_perekrut"), label="Kirim link via WA"),
}


def ambil(jenis):
    return JENIS.get(jenis)
