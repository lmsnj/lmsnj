"""Pendaftaran peserta & absensi acara."""
from django.db import transaction
from django.utils import timezone

from apps.calon.layanan import simpan_calon_publik
from apps.calon.models import RiwayatFollowUp, StatusCalon, ubah_status_calon

from .models import PesertaAcara

# Setelah hadir di acara, status calon minimal "tertarik" (SPEC 7.6).
STATUS_DINAIKKAN_SAAT_HADIR = {StatusCalon.BARU, StatusCalon.DIHUBUNGI, StatusCalon.TIDAK_BISA_DIHUBUNGI}


@transaction.atomic
def daftarkan_peserta(acara, form, perekrut=None):
    """Form publik (MinatForm) → Calon (baru atau yang sudah ada) + PesertaAcara."""
    calon, _ = simpan_calon_publik(form, acara.sekolah, acara.periode, sumber=acara.sumber, perekrut=perekrut,
                                   keterangan=f"Mendaftar acara {acara.nama}", kanal="acara")
    peserta, dibuat = PesertaAcara.objects.get_or_create(acara=acara, calon=calon)
    if dibuat:
        RiwayatFollowUp.objects.create(calon=calon, metode=RiwayatFollowUp.Metode.SISTEM,
                                       hasil=f"Terdaftar sebagai peserta acara {acara.nama}")
    return peserta, dibuat


@transaction.atomic
def tandai_hadir(peserta, hadir=True, petugas=None):
    peserta.hadir = hadir
    peserta.waktu_hadir = timezone.now() if hadir else None
    peserta.save(update_fields=["hadir", "waktu_hadir", "updated_at"])
    calon = peserta.calon
    if hadir and calon.status in STATUS_DINAIKKAN_SAAT_HADIR:
        ubah_status_calon(calon, StatusCalon.TERTARIK, petugas=petugas, metode=RiwayatFollowUp.Metode.SISTEM,
                          hasil=f"Hadir di acara {peserta.acara.nama}")
    return peserta
