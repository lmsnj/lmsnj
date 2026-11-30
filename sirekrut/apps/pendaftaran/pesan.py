"""Pembungkus lama pesan WA pendaftaran → template sekolah (apps.notifikasi)."""
from apps.core.utils import link_wa


def pesan_status(p, link_cek=None, request=None):
    from apps.notifikasi.registry import KODE_STATUS_PENDAFTARAN, pesan_pendaftaran

    kode = KODE_STATUS_PENDAFTARAN.get(p.status)
    return pesan_pendaftaran(p, kode, request) if kode else ""


def link_wa_status(p, link_cek=None, request=None):
    pesan = pesan_status(p, link_cek, request)
    return link_wa(p.no_wa_utama, pesan) if pesan else ""


def link_wa_berkas_ditolak(p, request=None):
    from apps.notifikasi.registry import pesan_berkas_perbaikan

    pesan = pesan_berkas_perbaikan(p, request)
    return link_wa(p.no_wa_utama, pesan) if pesan else ""
