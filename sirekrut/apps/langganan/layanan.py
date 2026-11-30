import calendar
import datetime

from django.db import transaction
from django.utils import timezone

from apps.sekolah.models import Sekolah

from .models import PerpanjanganLangganan


def tambah_bulan_tanggal(d, n):
    """Tanggal yang sama n bulan kemudian (31 Jan + 1 bulan → 28/29 Feb)."""
    tahun, bulan0 = divmod(d.month - 1 + n, 12)
    tahun, bulan = d.year + tahun, bulan0 + 1
    return datetime.date(tahun, bulan, min(d.day, calendar.monthrange(tahun, bulan)[1]))


@transaction.atomic
def perpanjang(sekolah, jumlah_bulan, nominal=0, catatan="", oleh=None):
    """
    Perpanjang langganan. Bila masih berjalan, disambung dari tanggal berakhir;
    bila sudah habis/trial lewat, dihitung mulai hari ini.
    """
    hari_ini = timezone.localdate()
    akhir_lama = sekolah.tgl_berakhir_langganan
    lanjut = sekolah.status_langganan == Sekolah.StatusLangganan.AKTIF and akhir_lama and akhir_lama >= hari_ini
    mulai = akhir_lama + datetime.timedelta(days=1) if lanjut else hari_ini
    berakhir = tambah_bulan_tanggal(mulai, jumlah_bulan) - datetime.timedelta(days=1)
    rec = PerpanjanganLangganan.objects.create(sekolah=sekolah, mulai=mulai, berakhir=berakhir,
                                               jumlah_bulan=jumlah_bulan, nominal=nominal, catatan=catatan,
                                               dibuat_oleh=oleh)
    sekolah.status_langganan = Sekolah.StatusLangganan.AKTIF
    sekolah.tgl_berakhir_langganan = berakhir
    sekolah.save(update_fields=["status_langganan", "tgl_berakhir_langganan", "updated_at"])
    return rec
