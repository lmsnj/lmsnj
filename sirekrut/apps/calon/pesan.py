"""
Pembungkus lama untuk pesan WA calon. Isi pesan kini diambil dari TemplatePesan
sekolah (apps.notifikasi), dengan teks bawaan bila belum diubah.
"""
from apps.core.utils import link_wa


def pesan_followup(calon, request=None):
    from apps.notifikasi.registry import pesan_followup as _p

    return _p(calon, request)


def link_wa_followup(calon, request=None):
    return link_wa(calon.no_wa_wali, pesan_followup(calon, request))


def link_wa_ke_humas(sekolah, nama):
    from apps.notifikasi.wa import isi_template

    return link_wa(sekolah.no_wa_humas, isi_template(sekolah, "ke_humas", nama=nama))


def link_wa_terima_kasih_acara(peserta, link=None):
    from apps.notifikasi.registry import pesan_terima_kasih_acara

    return link_wa(peserta.calon.no_wa_wali, pesan_terima_kasih_acara(peserta))


def link_wa_undangan_perekrut(perekrut, link_ref=None, link_dashboard=None):
    from apps.notifikasi.registry import pesan_undangan_perekrut

    return link_wa(perekrut.no_wa, pesan_undangan_perekrut(perekrut))


def link_wa_bagikan(sekolah, link_ref):
    """wa.me tanpa nomor: perekrut memilih sendiri kontak/grup tujuan."""
    from urllib.parse import quote

    from apps.notifikasi.wa import isi_template

    return "https://wa.me/?text=" + quote(isi_template(sekolah, "bagikan_perekrut", link=link_ref))
