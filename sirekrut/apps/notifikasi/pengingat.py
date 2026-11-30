"""Pengingat otomatis harian (SPEC Tahap 8): tugas & follow-up."""
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.calon.models import Calon
from apps.core.utils import url_situs
from apps.rencana.models import Tugas
from apps.sekolah.models import Sekolah

from .registry import pesan_pengingat_tugas
from .wa import antrikan, isi_template, sudah_dikirim_hari_ini

MAKS_NAMA_DI_PESAN = 10


def pengingat_tugas(sekolah, periode):
    jumlah = 0
    tugas = (Tugas.objects.filter(periode=periode, penanggung_jawab__isnull=False)
             .exclude(status=Tugas.Status.SELESAI).exclude(tgl_tenggat__isnull=True)
             .select_related("penanggung_jawab__profil", "sekolah"))
    for t in tugas:
        nomor = getattr(t.penanggung_jawab.profil, "no_wa", "")
        if t.indikator not in ("terlambat", "mendekati") or not nomor:
            continue
        if sudah_dikirim_hari_ini(t, "pengingat_tugas"):
            continue
        if antrikan(sekolah, nomor, pesan_pengingat_tugas(t), kode="pengingat_tugas", terkait=t):
            jumlah += 1
    return jumlah


def pengingat_followup(sekolah, periode):
    """Satu ringkasan per petugas: calon jatuh tempo follow-up + baru > 3 hari belum dihubungi."""
    User = get_user_model()
    calon = Calon.objects.filter(periode=periode)
    perlu = (calon.perlu_followup_hari_ini() | calon.belum_dihubungi_lama()).distinct().select_related("sekolah_asal")
    per_petugas = {}
    for c in perlu:
        per_petugas.setdefault(c.petugas_followup_id, []).append(c)
    jumlah = 0
    link = url_situs(reverse("calon:list") + "?daftar=hari_ini")
    for uid, daftar in per_petugas.items():
        if uid is None:  # belum ada petugas → ke WA Humas sekolah
            nama, nomor, terkait = "Tim Humas", sekolah.no_wa_humas, sekolah
        else:
            u = User.objects.filter(pk=uid).select_related("profil").first()
            nama = (u.get_full_name() or u.get_username()) if u else ""
            nomor, terkait = getattr(getattr(u, "profil", None), "no_wa", ""), u
        if not nomor or sudah_dikirim_hari_ini(terkait, "pengingat_followup", tujuan=nomor):
            continue
        baris = [f"• {c.nama} ({c.nama_sekolah_asal or '-'})" for c in daftar[:MAKS_NAMA_DI_PESAN]]
        if len(daftar) > MAKS_NAMA_DI_PESAN:
            baris.append(f"• dan {len(daftar) - MAKS_NAMA_DI_PESAN} lainnya")
        isi = isi_template(sekolah, "pengingat_followup", nama=nama, jumlah=len(daftar),
                           daftar_calon="\n".join(baris), link=link)
        if antrikan(sekolah, nomor, isi, kode="pengingat_followup", terkait=terkait):
            jumlah += 1
    return jumlah


def buat_pengingat_semua():
    hasil = {}
    for s in Sekolah.objects.filter(wa_mode=Sekolah.WaMode.GATEWAY).exclude(wa_token=""):
        if not s.is_gateway_wa or s.periode_aktif is None:
            continue
        hasil[s.nama] = (pengingat_tugas(s, s.periode_aktif), pengingat_followup(s, s.periode_aktif))
    return hasil

