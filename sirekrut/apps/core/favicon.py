"""Favicon dinamis: logo sekolah bila ada, selain itu kotak warna utama + inisial sekolah."""
import re

from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils.html import escape
from django.views.decorators.http import require_GET

from .context_processors import WARNA_DEFAULT

# Kata yang dilewati saat mengambil inisial, mis. "SMK Negeri 1 Harapan Bangsa" → "HB"
KATA_UMUM = {
    "sd", "sdn", "sdit", "mi", "min", "smp", "smpn", "smpit", "mts", "mtsn", "sma", "sman", "smait", "ma", "man",
    "smk", "smkn", "smks", "slb", "negeri", "swasta", "islam", "terpadu", "it", "pondok", "pesantren", "ponpes",
    "sekolah", "madrasah", "yayasan",
}


def inisial(nama):
    kata = [k for k in re.findall(r"[A-Za-z]+", nama or "") if k.lower() not in KATA_UMUM]
    huruf = "".join(k[0] for k in kata[:2]).upper()
    return huruf or (nama or "S").strip()[:1].upper() or "S"


def svg_ikon(teks, warna):
    warna = warna if re.fullmatch(r"#[0-9A-Fa-f]{6}", warna or "") else WARNA_DEFAULT
    ukuran = 34 if len(teks) == 1 else 26
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<rect width="64" height="64" rx="14" fill="{warna}"/>'
        f'<text x="32" y="32" dy=".35em" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" '
        f'font-weight="800" font-size="{ukuran}" fill="#fff">{escape(teks)}</text></svg>'
    )


def _respons(svg):
    resp = HttpResponse(svg, content_type="image/svg+xml")
    resp["Cache-Control"] = "public, max-age=86400"
    return resp


@require_GET
def favicon_bawaan(request):
    return _respons(svg_ikon("S", WARNA_DEFAULT))


@require_GET
def favicon_sekolah(request, slug):
    from apps.sekolah.models import Sekolah

    s = get_object_or_404(Sekolah, slug=slug)
    if s.logo:
        return redirect(s.logo.url)
    return _respons(svg_ikon(inisial(s.nama), s.warna_utama))


@require_GET
def favicon_ico(request):
    """Browser sering meminta /favicon.ico langsung; arahkan ke ikon SVG bawaan (hindari 404 di log)."""
    return redirect("favicon", permanent=True)
