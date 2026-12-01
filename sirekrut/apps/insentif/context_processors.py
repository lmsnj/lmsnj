def pemutus_insentif(request):
    """Tampilkan menu persetujuan bagi pemutus yang ditunjuk di alur persetujuan (mis. Bendahara berperan Anggota)."""
    u = getattr(request, "user", None)
    if not u or not u.is_authenticated or u.has_perm("insentif.view_klaiminsentif"):
        return {}
    profil = getattr(u, "profil", None)
    if profil is None or profil.sekolah_id is None:
        return {}
    from django.db.models import Q

    from .models import TahapPersetujuan

    ada = TahapPersetujuan.objects.filter(sekolah_id=profil.sekolah_id).filter(
        Q(pengguna=u) | Q(peran=profil.peran)).exists()
    return {"pemutus_insentif": ada}
