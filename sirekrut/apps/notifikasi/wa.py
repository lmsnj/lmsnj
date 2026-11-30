"""
Lapisan abstraksi WhatsApp (SPEC bag. 4 & 7.9), dua mode:

1. link (default): petugas membuka wa.me dengan pesan terisi → dicatat di LogPesan (status "link").
2. gateway: pesan dimasukkan ANTRIAN lalu dikirim oleh `python manage.py kirim_wa`
   (dijalankan cron tiap menit) dengan jeda antar pesan & batas harian per sekolah.
"""
import datetime
import string
from collections import defaultdict

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.core.utils import link_wa, normalisasi_wa

from . import gateway
from .models import LogPesan, TemplatePesan
from .pesan_default import TEMPLATE_BAWAAN

MAKS_PERCOBAAN = 3
JEDA_ULANG_MENIT = 5


class _Kosong(defaultdict):
    def __missing__(self, key):
        return ""


def isi_template(sekolah, kode, **nilai):
    """Isi template milik sekolah (atau bawaan). Placeholder tak dikenal → kosong, tidak error."""
    tpl = None
    if sekolah is not None and getattr(sekolah, "pk", None):
        tpl = TemplatePesan.objects.filter(sekolah=sekolah, kode=kode).values_list("isi", flat=True).first()
    if tpl is None:
        tpl = TEMPLATE_BAWAAN[kode][2]
    nilai.setdefault("sekolah", sekolah.nama if sekolah else "")
    teks = string.Formatter().vformat(tpl, (), _Kosong(str, {k: ("" if v is None else v) for k, v in nilai.items()}))
    return teks.replace("Bapak/Ibu ,", "Bapak/Ibu,").replace("  ", " ").strip()


def _terkait_kw(terkait):
    if terkait is None:
        return {}
    return {"content_type": ContentType.objects.get_for_model(terkait), "object_id": terkait.pk}


def catat_link(sekolah, nomor, isi, kode="", terkait=None, oleh=None):
    """Mode link: catat bahwa petugas membuka wa.me; kembalikan URL wa.me."""
    no = normalisasi_wa(nomor)
    LogPesan.objects.create(sekolah=sekolah, tujuan=no, isi=isi, kode=kode, mode=LogPesan.Mode.LINK,
                            status=LogPesan.Status.LINK, waktu_kirim=timezone.now(), dibuat_oleh=oleh,
                            **_terkait_kw(terkait))
    return link_wa(no, isi)


@transaction.atomic
def antrikan(sekolah, nomor, isi, kode="", terkait=None, oleh=None):
    """Mode gateway: masukkan ke antrian dengan jadwal berjeda dari pesan antri terakhir sekolah ini."""
    no = normalisasi_wa(nomor)
    if not no:
        return None
    sekarang = timezone.now()
    terakhir = LogPesan.objects.select_for_update().filter(
        sekolah=sekolah, mode=LogPesan.Mode.GATEWAY, status=LogPesan.Status.ANTRI).aggregate(t=Max("dijadwalkan"))["t"]
    jadwal = max(sekarang, terakhir + datetime.timedelta(seconds=sekolah.wa_jeda_detik)) if terakhir else sekarang
    return LogPesan.objects.create(sekolah=sekolah, tujuan=no, isi=isi, kode=kode, mode=LogPesan.Mode.GATEWAY,
                                   status=LogPesan.Status.ANTRI, dijadwalkan=jadwal, dibuat_oleh=oleh,
                                   **_terkait_kw(terkait))


def sudah_dikirim_hari_ini(terkait, kode, tujuan=None):
    hari_ini = timezone.localdate()
    awal = timezone.make_aware(datetime.datetime.combine(hari_ini, datetime.time.min))
    qs = LogPesan.objects.filter(kode=kode, created_at__gte=awal, **_terkait_kw(terkait)).exclude(
        status__in=[LogPesan.Status.GAGAL, LogPesan.Status.BATAL])
    if tujuan:
        qs = qs.filter(tujuan=normalisasi_wa(tujuan))
    return qs.exists()


def terkirim_hari_ini(sekolah):
    awal = timezone.make_aware(datetime.datetime.combine(timezone.localdate(), datetime.time.min))
    return LogPesan.objects.filter(sekolah=sekolah, mode=LogPesan.Mode.GATEWAY, status=LogPesan.Status.TERKIRIM,
                                   waktu_kirim__gte=awal).count()


def proses_antrian(batas=50, tidur=None):
    """
    Kirim pesan antri yang jadwalnya sudah tiba. Jeda antar pesan per sekolah sudah
    diatur lewat `dijadwalkan`; `tidur(detik)` opsional untuk jeda nyata di proses.
    Mengembalikan (terkirim, gagal, ditunda).
    """
    terkirim = gagal = ditunda = 0
    kuota_sisa = {}
    antrian = (LogPesan.objects.filter(status=LogPesan.Status.ANTRI, mode=LogPesan.Mode.GATEWAY,
                                       dijadwalkan__lte=timezone.now())
               .select_related("sekolah").order_by("dijadwalkan", "pk")[:batas])
    for i, log in enumerate(antrian):
        s = log.sekolah
        if s.pk not in kuota_sisa:
            kuota_sisa[s.pk] = s.wa_batas_harian - terkirim_hari_ini(s)
        if s.is_hanya_baca or not s.is_gateway_wa:
            log.status, log.galat = LogPesan.Status.BATAL, "Mode gateway tidak aktif / langganan tidak aktif."
            log.save(update_fields=["status", "galat", "updated_at"])
            continue
        if kuota_sisa[s.pk] <= 0:
            besok = timezone.localdate() + datetime.timedelta(days=1)
            log.dijadwalkan = timezone.make_aware(datetime.datetime.combine(besok, datetime.time(7, 0)))
            log.save(update_fields=["dijadwalkan", "updated_at"])
            ditunda += 1
            continue
        if tidur and i:
            tidur(min(s.wa_jeda_detik, 60))
        log.percobaan += 1
        try:
            gateway.kirim(s, log.tujuan, log.isi)
        except gateway.GalatGateway as e:
            log.galat = str(e)[:300]
            if log.percobaan >= MAKS_PERCOBAAN:
                log.status = LogPesan.Status.GAGAL
                gagal += 1
            else:
                log.dijadwalkan = timezone.now() + datetime.timedelta(minutes=JEDA_ULANG_MENIT * log.percobaan)
                ditunda += 1
        else:
            log.status, log.waktu_kirim, log.galat = LogPesan.Status.TERKIRIM, timezone.now(), ""
            kuota_sisa[s.pk] -= 1
            terkirim += 1
        log.save()
    return terkirim, gagal, ditunda
