"""
Penentuan sekolah (tenant) aktif untuk sebuah request.

- Staf biasa: sekolah dari `user.profil.sekolah` (tidak bisa diganti).
- Super Admin CV: memilih sekolah yang sedang dikelola; disimpan di session.
"""
SESSION_KEY_SEKOLAH = "sekolah_aktif_id"


def is_super_admin(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    profil = getattr(user, "profil", None)
    return bool(profil and profil.is_super_admin)


def get_sekolah_aktif(request):
    """Kembalikan objek Sekolah aktif untuk request, atau None."""
    if hasattr(request, "_sekolah_aktif_cache"):
        return request._sekolah_aktif_cache

    from apps.sekolah.models import Sekolah

    user = request.user
    sekolah = None
    if user.is_authenticated:
        if is_super_admin(user):
            sid = request.session.get(SESSION_KEY_SEKOLAH)
            if sid:
                sekolah = Sekolah.objects.filter(pk=sid).first()
        else:
            profil = getattr(user, "profil", None)
            sekolah = profil.sekolah if profil else None

    request._sekolah_aktif_cache = sekolah
    return sekolah


def set_sekolah_aktif(request, sekolah):
    """Hanya untuk Super Admin: ganti sekolah yang sedang dikelola."""
    if sekolah is None:
        request.session.pop(SESSION_KEY_SEKOLAH, None)
    else:
        request.session[SESSION_KEY_SEKOLAH] = sekolah.pk
    request._sekolah_aktif_cache = sekolah
