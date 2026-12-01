import datetime
import re
from urllib.parse import quote


def normalisasi_wa(nomor):
    """Ubah nomor HP Indonesia ke format internasional tanpa tanda: 62xxxxxxxx."""
    digit = re.sub(r"\D", "", nomor or "")
    if digit.startswith("0"):
        digit = "62" + digit[1:]
    elif digit.startswith("8"):
        digit = "62" + digit
    return digit


def link_wa(nomor, pesan=""):
    """Link wa.me (mode `link`): dibuka petugas, pesan sudah terisi."""
    no = normalisasi_wa(nomor)
    if not no:
        return ""
    url = f"https://wa.me/{no}"
    if pesan:
        url += "?text=" + quote(pesan)
    return url


# ---------------------------------------------------------------- tanggal per bulan


def awal_bulan(d):
    return d.replace(day=1)


def tambah_bulan(d, n):
    """Tanggal 1 pada bulan `d` + n bulan."""
    tahun, bulan0 = divmod(d.month - 1 + n, 12)
    return datetime.date(d.year + tahun, bulan0 + 1, 1)


def akhir_bulan(d):
    return tambah_bulan(d, 1) - datetime.timedelta(days=1)


def selisih_bulan(a, b):
    """Jumlah bulan dari a ke b (b - a)."""
    return (b.year - a.year) * 12 + (b.month - a.month)


def daftar_bulan(mulai, selesai):
    """Daftar tanggal 1 tiap bulan dari `mulai` s.d. `selesai` (inklusif)."""
    return [tambah_bulan(awal_bulan(mulai), i) for i in range(selisih_bulan(mulai, selesai) + 1)]


def validasi_no_wa(nomor):
    """Raise ValidationError bila bukan nomor HP Indonesia yang masuk akal."""
    from django.core.exceptions import ValidationError

    no = normalisasi_wa(nomor)
    if not (no.startswith("628") and 10 <= len(no) <= 15):
        raise ValidationError("Nomor WhatsApp tidak valid. Contoh: 0812 3456 7890.")


def tampil_wa(nomor):
    """'6281234567890' → '0812-3456-7890' untuk ditampilkan."""
    no = normalisasi_wa(nomor)
    if not no.startswith("62"):
        return nomor or ""
    lokal = "0" + no[2:]
    return "-".join([lokal[:4], lokal[4:8], lokal[8:]]).strip("-")


def url_absolut(request, path):
    """URL lengkap untuk QR/link bagikan; memakai SITE_URL bila diisi."""
    from django.conf import settings

    if settings.SITE_URL:
        return settings.SITE_URL + path
    return request.build_absolute_uri(path)


def ip_klien(request):
    terusan = request.META.get("HTTP_X_FORWARDED_FOR", "")
    return terusan.split(",")[0].strip() if terusan else request.META.get("REMOTE_ADDR", "")


def lewat_batas(request, kunci, maks, detik):
    """Rate limit sederhana per IP (cache). True = sudah melewati batas."""
    from django.core.cache import cache

    k = f"batas:{kunci}:{ip_klien(request)}"
    jumlah = cache.get(k, 0)
    if jumlah >= maks:
        return True
    cache.set(k, jumlah + 1, detik)
    return False


def youtube_embed(url):
    """URL YouTube (watch, youtu.be, shorts, embed) → URL embed privasi-tinggi, atau '' bila bukan YouTube."""
    from urllib.parse import parse_qs, urlparse

    if not url:
        return ""
    u = urlparse(url.strip())
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    vid = ""
    if host == "youtu.be":
        vid = u.path.lstrip("/").split("/")[0]
    elif host in ("youtube.com", "youtube-nocookie.com"):
        if u.path == "/watch":
            vid = parse_qs(u.query).get("v", [""])[0]
        elif u.path.startswith(("/shorts/", "/embed/", "/live/")):
            vid = u.path.split("/")[2] if len(u.path.split("/")) > 2 else ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", vid or ""):
        return ""
    return f"https://www.youtube-nocookie.com/embed/{vid}"


def url_situs(path, request=None):
    """URL absolut untuk isi pesan; di luar request (cron) memakai SITE_URL."""
    from django.conf import settings

    if request is not None:
        return url_absolut(request, path)
    return (settings.SITE_URL or "") + path


def saring_cari(qs, q, kolom, kolom_wa=()):
    """
    Saring queryset dengan kata kunci `q` (tidak peka huruf besar) pada `kolom`.
    Nomor WA di `kolom_wa` juga cocok bila diketik 0812…/812…/62812… .
    Kata kunci kosong → queryset apa adanya.
    """
    from django.db.models import Q

    q = (q or "").strip()
    if not q:
        return qs
    syarat = Q()
    for k in kolom:
        syarat |= Q(**{f"{k}__icontains": q})
    digit = re.sub(r"\D", "", q)
    if kolom_wa and len(digit) >= 4:
        for k in kolom_wa:
            syarat |= Q(**{f"{k}__icontains": digit}) | Q(**{f"{k}__icontains": normalisasi_wa(digit)})
    return qs.filter(syarat).distinct()
