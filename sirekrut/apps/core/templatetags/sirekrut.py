from django import template

from apps.core.context_processors import hex_ke_rgb

register = template.Library()


@register.filter
def rgb(hex_warna):
    """Ubah warna hex menjadi 'r g b' untuk CSS variable."""
    return hex_ke_rgb(hex_warna)


@register.filter
def rupiah(nilai):
    """12500 → 'Rp12.500'."""
    try:
        n = int(nilai)
    except (TypeError, ValueError):
        return nilai
    return "Rp" + f"{n:,}".replace(",", ".")


@register.filter
def persen(nilai, desimal=0):
    """0.35 → '35%'."""
    try:
        angka = float(nilai) * 100
    except (TypeError, ValueError):
        return nilai
    teks = f"{angka:.{int(desimal)}f}".replace(".", ",")
    return f"{teks}%"


@register.filter
def nomor_wa(nomor):
    """'0812-3456 789' → '628123456789' (format wa.me)."""
    from apps.core.utils import normalisasi_wa

    return normalisasi_wa(nomor)


@register.filter
def nama_user(user, kosong=""):
    """Nama lengkap user, atau username; `kosong` bila user None."""
    if not user:
        return kosong
    return user.get_full_name() or user.get_username()


@register.filter
def wa_tampil(nomor):
    from apps.core.utils import tampil_wa

    return tampil_wa(nomor)


@register.filter
def sorot(teks):
    """'Sekolah *Unggul*' → 'Sekolah <span class="text-aksen">Unggul</span>' (teks lain di-escape)."""
    import re

    from django.utils.html import escape
    from django.utils.safestring import mark_safe

    aman = escape(teks or "")
    return mark_safe(re.sub(r"\*([^*]+)\*", r'<span class="text-aksen">\1</span>', aman))


@register.filter
def tanpa_bintang(teks):
    return (teks or "").replace("*", "")


@register.filter
def youtube(url):
    from apps.core.utils import youtube_embed

    return youtube_embed(url)
