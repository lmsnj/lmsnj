"""
Batas fitur saat langganan habis/nonaktif (SPEC 7.10): panel sekolah menjadi HANYA-BACA.
Semua permintaan yang mengubah data (POST/PUT/PATCH/DELETE) ke /panel/ ditolak,
kecuali untuk Super Admin CV. Halaman publik tidak dibatasi di sini.
"""
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect

from apps.core.tenant import get_sekolah_aktif, is_super_admin

METODE_AMAN = {"GET", "HEAD", "OPTIONS", "TRACE"}
PESAN = "Langganan sekolah sudah {status}: panel dalam mode hanya-baca. Hubungi penyedia SIREKRUT untuk memperpanjang."


class LanggananMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (request.method not in METODE_AMAN and request.path.startswith("/panel/")
                and getattr(request, "user", None) is not None and request.user.is_authenticated
                and not is_super_admin(request.user)):
            sekolah = get_sekolah_aktif(request)
            if sekolah is not None and sekolah.is_hanya_baca:
                teks = PESAN.format(status="habis" if sekolah.status_efektif == "habis" else "dinonaktifkan")
                if request.headers.get("HX-Request"):
                    return HttpResponse(f'<span class="text-xs font-semibold text-red-600">{teks}</span>', status=403)
                messages.error(request, teks)
                return redirect(request.META.get("HTTP_REFERER") or "core:beranda")
        return self.get_response(request)
