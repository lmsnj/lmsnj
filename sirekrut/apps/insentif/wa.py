"""Tombol WA "kirim link konfirmasi ke wali" memakai registry notifikasi (tercatat di log WA)."""
from django.urls import reverse
from django.utils import timezone

from apps.core.utils import url_situs


def _susun(klaim, request):
    from .layanan import pesan_konfirmasi

    link = url_situs(reverse("publik:konfirmasi_perekrut", args=[klaim.sekolah.slug, klaim.token_konfirmasi]), request)
    return klaim.calon.no_wa_wali, pesan_konfirmasi(klaim, link), "konfirmasi_perekrut"


def _setelah(klaim, request, log):
    if not klaim.konfirmasi_dikirim_pada:
        klaim.konfirmasi_dikirim_pada = timezone.now()
        klaim.save(update_fields=["konfirmasi_dikirim_pada", "updated_at"])


def daftarkan_jenis_wa():
    from apps.notifikasi import registry

    registry.JENIS["insentif_konfirmasi"] = registry.JenisWA(
        "insentif.KlaimInsentif", ("insentif.setujui_klaim",), _susun, setelah=_setelah,
        label="Kirim link konfirmasi ke wali")
