from .tenant import get_sekolah_aktif, is_super_admin

WARNA_DEFAULT = "#059669"


def hex_ke_rgb(hex_warna):
    """'#059669' → '5 150 105' (untuk CSS variable Tailwind)."""
    h = (hex_warna or WARNA_DEFAULT).lstrip("#")
    if len(h) != 6:
        h = WARNA_DEFAULT.lstrip("#")
    try:
        return " ".join(str(int(h[i : i + 2], 16)) for i in (0, 2, 4))
    except ValueError:
        return "5 150 105"


def _tailwind_build():
    """True bila memakai static/css/tailwind.css hasil build (bukan CDN)."""
    from pathlib import Path

    from django.conf import settings

    mode = getattr(settings, "TAILWIND_MODE", "auto")
    if mode in ("cdn", "build"):
        return mode == "build"
    return (Path(settings.BASE_DIR) / "static" / "css" / "tailwind.css").exists()


def aset(request):
    return {"tailwind_build": _tailwind_build()}


def sekolah_aktif(request):
    """Sediakan sekolah aktif, periode aktif & warna tema untuk semua template panel."""
    ctx = {"is_super_admin": False, "sekolah_aktif": None, "periode_aktif": None}
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return ctx

    sekolah = get_sekolah_aktif(request)
    ctx["sekolah_aktif"] = sekolah
    ctx["is_super_admin"] = is_super_admin(user)
    if sekolah is not None:
        ctx["periode_aktif"] = sekolah.periode_aktif
        ctx["warna_utama_rgb"] = hex_ke_rgb(sekolah.warna_utama)
    if ctx["is_super_admin"]:
        from apps.sekolah.models import Sekolah

        ctx["daftar_sekolah"] = Sekolah.objects.only("id", "nama").order_by("nama")
    return ctx
