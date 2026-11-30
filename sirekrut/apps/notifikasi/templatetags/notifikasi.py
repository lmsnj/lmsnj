from django import template

from apps.notifikasi import registry

register = template.Library()


@register.inclusion_tag("notifikasi/_tombol_wa.html", takes_context=True)
def tombol_wa(context, jenis, obj, label="", kecil=False):
    """
    Tombol WA seragam: mode link → buka wa.me (dicatat di log), mode gateway → masuk antrian.
    Tidak tampil bila user tak berizin; tampil keterangan bila nomor/isi kosong.
    """
    request = context.get("request")
    j = registry.ambil(jenis)
    hasil = {"tampil": False}
    if j is None or request is None or not request.user.has_perms(j.izin):
        return hasil
    nomor, isi, _ = j.susun(obj, request)
    sekolah = obj.sekolah
    return {
        "tampil": True, "ada": bool(nomor and isi), "jenis": jenis, "pk": obj.pk,
        "label": label or j.label, "gateway": sekolah.is_gateway_wa, "kecil": kecil,
        "pratinjau": isi,
    }
