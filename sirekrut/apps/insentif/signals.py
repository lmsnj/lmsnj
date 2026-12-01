"""Klaim insentif mengikuti perubahan data calon, pendaftaran, PJ sekolah asal, dan skema."""
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.calon.models import Calon
from apps.pendaftaran.models import Pendaftaran
from apps.referensi.models import Perekrut

from .models import AturanInsentif, BonusCapaian, KlaimInsentif, SkemaInsentif


def _perlu_sinkron(calon):
    from .layanan import pj_sekolah_asal

    return bool(calon.perekrut_id or (calon.sekolah_asal_id and pj_sekolah_asal(calon))
                or KlaimInsentif.objects.filter(calon_id=calon.pk).exists())


@receiver(post_save, sender=Calon, dispatch_uid="insentif_calon")
def _calon(sender, instance, raw=False, **kwargs):
    if raw:
        return
    from .layanan import catat_jejak, sinkron_klaim

    tertunda = instance.__dict__.pop("_jejak_tertunda", None)
    if tertunda:
        catat_jejak(instance, **tertunda)
    if _perlu_sinkron(instance):
        sinkron_klaim(instance)


@receiver(post_save, sender=Pendaftaran, dispatch_uid="insentif_pendaftaran")
def _pendaftaran(sender, instance, raw=False, **kwargs):
    if raw or not instance.calon_id:
        return
    from .layanan import sinkron_klaim

    calon = Calon.objects.filter(pk=instance.calon_id).select_related("perekrut").first()
    if calon and _perlu_sinkron(calon):
        sinkron_klaim(calon)


@receiver(post_save, sender=Perekrut, dispatch_uid="insentif_pj")
def _perekrut(sender, instance, raw=False, created=False, **kwargs):
    """PJ sekolah asal ditetapkan/diganti/dinonaktifkan → klaim siswa sekolah itu ikut menyesuaikan."""
    if raw:
        return
    from .layanan import sinkron_calon_sekolah_asal, sinkron_klaim

    lama = list(KlaimInsentif.objects.filter(perekrut=instance, dasar="pj_sekolah").select_related("calon"))
    if instance.sekolah_asal_id:
        sinkron_calon_sekolah_asal(instance.periode_id, [instance.sekolah_asal_id])
    for k in lama:
        if k.calon.sekolah_asal_id != instance.sekolah_asal_id or not instance.is_aktif:
            sinkron_klaim(k.calon)


@receiver(post_save, sender=SkemaInsentif, dispatch_uid="insentif_skema")
def _skema(sender, instance, raw=False, **kwargs):
    if raw:
        return
    from .layanan import sinkron_periode

    sinkron_periode(instance.periode)  # pemicu/kebijakan PJ bisa berubah → status & pihak berhak ikut berubah


@receiver([post_save, post_delete], sender=AturanInsentif, dispatch_uid="insentif_aturan")
@receiver([post_save, post_delete], sender=BonusCapaian, dispatch_uid="insentif_bonus")
def _nominal(sender, instance, raw=False, **kwargs):
    if raw:
        return
    from .layanan import hitung_ulang_periode

    skema = SkemaInsentif.objects.filter(pk=instance.skema_id).first()
    if skema is not None:
        hitung_ulang_periode(skema.periode)
