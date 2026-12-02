"""Aturan bisnis pendaftaran: kuota, nomor, kirim, status & sinkron ke Calon."""
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.utils import timezone

from apps.calon.layanan import cari_perekrut, cari_sumber
from apps.calon.models import Calon, RiwayatFollowUp, StatusCalon, ubah_status_calon
from apps.promosi.models import SekolahAsal
from apps.sekolah.models import Jurusan

from .models import (
    BERKAS_WAJIB, STATUS_AKTIF, TRANSISI, BerkasPendaftaran, Pendaftaran, RiwayatStatusPendaftaran, StatusPendaftaran,
)

UKURAN_MAKS_BERKAS = 2 * 1024 * 1024
TANDA_TANGAN_BERKAS = {  # cek isi berkas, bukan hanya ekstensi
    ".pdf": [b"%PDF"],
    ".png": [b"\x89PNG"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
}


def validasi_berkas(f):
    nama = f.name.lower()
    ext = next((e for e in TANDA_TANGAN_BERKAS if nama.endswith(e)), None)
    if ext is None:
        raise ValidationError("Format berkas harus JPG, PNG, atau PDF.")
    if f.size > UKURAN_MAKS_BERKAS:
        raise ValidationError("Ukuran berkas maksimal 2 MB. Coba foto ulang dengan resolusi lebih kecil.")
    awal = f.read(8)
    f.seek(0)
    if not any(awal.startswith(t) for t in TANDA_TANGAN_BERKAS[ext]):
        raise ValidationError("Isi berkas tidak sesuai formatnya. Unggah ulang berkas asli (JPG/PNG/PDF).")


def gelombang_dibuka(periode, hari_ini=None):
    if periode is None:
        return None
    hari_ini = hari_ini or timezone.localdate()
    return periode.gelombang_set.filter(tgl_buka__lte=hari_ini, tgl_tutup__gte=hari_ini).order_by("tgl_buka").first()


def kuota_jurusan(periode, kecuali=None):
    """Sisa kuota per jurusan aktif. Terisi = pendaftaran aktif (dikirim, belum ditolak/mundur)."""
    if periode is None:
        return []
    kuota = dict(periode.kuotajurusan_set.values_list("jurusan_id", "kuota"))
    qs = Pendaftaran.objects.filter(periode=periode, status__in=STATUS_AKTIF)
    if kecuali:
        qs = qs.exclude(pk=kecuali.pk)
    terisi = {}
    for p in qs.only("jurusan_diterima_id", "jurusan_pilihan_1_id"):
        jid = p.jurusan_diterima_id or p.jurusan_pilihan_1_id
        terisi[jid] = terisi.get(jid, 0) + 1
    hasil = []
    for j in Jurusan.objects.for_sekolah(periode.sekolah_id).filter(is_aktif=True):
        k = kuota.get(j.pk) or 0
        t = terisi.get(j.pk, 0)
        hasil.append({"jurusan": j, "kuota": k, "terisi": t, "sisa": max(k - t, 0) if k else None,
                      "penuh": bool(k) and t >= k})
    return hasil


def berkas_kurang(pendaftaran):
    ada = set(pendaftaran.berkas.values_list("jenis", flat=True))
    return [BerkasPendaftaran.Jenis(j) for j in BERKAS_WAJIB if j not in ada]


def berkas_wajib_belum_valid(pendaftaran):
    valid = set(pendaftaran.berkas.filter(status_verifikasi=BerkasPendaftaran.StatusVerifikasi.VALID)
                .values_list("jenis", flat=True))
    return [BerkasPendaftaran.Jenis(j) for j in BERKAS_WAJIB if j not in valid]


def awalan_nomor(periode):
    return f"SPMB-{periode.tgl_selesai.year}-"


def nomor_berikutnya(periode):
    awalan = awalan_nomor(periode)
    angka = [int(n[len(awalan):]) for n in Pendaftaran.objects.filter(
        sekolah_id=periode.sekolah_id, no_pendaftaran__startswith=awalan).values_list("no_pendaftaran", flat=True)
        if n[len(awalan):].isdigit()]
    return f"{awalan}{(max(angka) if angka else 0) + 1:04d}"


def cek_siap_kirim(p):
    """Daftar masalah (kosong = siap dikirim)."""
    masalah = []
    if not p.persetujuan_data:
        masalah.append("Persetujuan orang tua/wali belum dicentang (langkah 2).")
    if not p.no_wa_utama:
        masalah.append("No. WA utama belum diisi (langkah 2).")
    if not p.jurusan_pilihan_1_id:
        masalah.append("Jurusan pilihan 1 belum dipilih (langkah 3).")
    kurang = berkas_kurang(p)
    if kurang:
        masalah.append("Berkas wajib belum diunggah: " + ", ".join(j.label for j in kurang) + " (langkah 4).")
    if gelombang_dibuka(p.periode) is None:
        masalah.append("Saat ini tidak ada gelombang pendaftaran yang dibuka.")
    lama = cari_calon_untuk(p)
    if lama is not None and hasattr(lama, "pendaftaran") and lama.pendaftaran.pk != p.pk and not lama.pendaftaran.is_draft:
        masalah.append(f"Nama & no. WA ini sudah terdaftar dengan nomor {lama.pendaftaran.no_pendaftaran}. "
                       "Silakan gunakan menu Cek Status.")
    return masalah


def cari_calon_untuk(p):
    sama = Calon.objects.cari_identitas(p.sekolah, p.periode, p.nisn, p.nik)
    if sama:
        return sama
    dobel = Calon.objects.cari_duplikat(p.sekolah, p.periode, p.no_wa_utama, p.nama_lengkap, nisn=p.nisn, nik=p.nik)
    return dobel[0] if dobel else None


def _hubungkan_calon(p, kanal="link_daftar"):
    """Pendaftaran → Calon (pakai data calon lama bila nama & no. WA cocok).

    `kanal` = jenis jejak perekrut yang dicatat (None: dicatat sendiri oleh pemanggil)."""
    calon = cari_calon_untuk(p)
    sa = SekolahAsal.objects.for_sekolah(p.sekolah).filter(nama__iexact=p.asal_sekolah.strip()).first()
    sumber = cari_sumber(p.sekolah, p.periode, p.kode_src)
    perekrut = cari_perekrut(p.sekolah, p.periode, p.kode_ref)
    if sumber is None and perekrut is not None:
        sumber = perekrut.sumber
    if calon is None:
        calon = Calon(
            sekolah=p.sekolah, periode=p.periode, nama=p.nama_lengkap, jenis_kelamin=p.jenis_kelamin,
            sekolah_asal=sa, sekolah_asal_lain="" if sa else p.asal_sekolah, kelas="IX",
            jurusan_minat_1=p.jurusan_pilihan_1, jurusan_minat_2=p.jurusan_pilihan_2,
            nama_wali=p.nama_wali_utama, no_wa_wali=p.no_wa_utama, alamat_desa=p.desa, kecamatan=p.kecamatan,
            kabupaten=p.kabupaten, persetujuan_data=True, sumber=sumber, perekrut=perekrut, nisn=p.nisn, nik=p.nik,
        )
        if perekrut and kanal:
            calon._jejak_tertunda = {"perekrut": perekrut, "kanal": kanal, "keterangan": "Tercatat saat pendaftaran"}
        calon.save()
        RiwayatFollowUp.objects.create(calon=calon, metode=RiwayatFollowUp.Metode.SISTEM,
                                       hasil="Terdata dari pendaftaran online")
    else:
        if sumber and not calon.sumber_id:
            calon.sumber = sumber
        if perekrut and not calon.perekrut_id:
            calon.perekrut = perekrut
        calon.nisn = calon.nisn or p.nisn
        calon.nik = calon.nik or p.nik
        if perekrut and kanal:
            from apps.insentif.layanan import catat_jejak
            catat_jejak(calon, perekrut, kanal, keterangan="Tercatat saat pendaftaran")
        calon.save()
    return calon


@transaction.atomic
def kirim_pendaftaran(p):
    masalah = cek_siap_kirim(p)
    if masalah:
        raise ValidationError(masalah)
    p.calon = _hubungkan_calon(p)
    p.gelombang = gelombang_dibuka(p.periode)
    p.status = StatusPendaftaran.MENUNGGU
    p.diajukan_pada = timezone.now()
    for _ in range(5):  # cadangan bila dua pendaftar mengirim di saat bersamaan
        p.no_pendaftaran = nomor_berikutnya(p.periode)
        try:
            with transaction.atomic():
                p.save()
            break
        except IntegrityError:
            continue
    else:
        raise ValidationError("Gagal membuat nomor pendaftaran, silakan coba lagi.")
    RiwayatStatusPendaftaran.objects.create(pendaftaran=p, status_lama=StatusPendaftaran.DRAFT,
                                            status_baru=p.status, catatan="Dikirim oleh pendaftar")
    sinkron_calon(p)
    if p.sekolah.is_gateway_wa:
        from apps.notifikasi.registry import pesan_pendaftaran
        from apps.notifikasi.wa import antrikan

        antrikan(p.sekolah, p.no_wa_utama, pesan_pendaftaran(p, "konfirmasi_daftar"), kode="konfirmasi_daftar",
                 terkait=p)
    return p


def sinkron_calon(p, petugas=None):
    """Status Calon mengikuti status pendaftaran (SPEC: daftar_ulang → Calon daftar_ulang)."""
    if not p.calon_id:
        return
    if p.status == StatusPendaftaran.DAFTAR_ULANG:
        target = StatusCalon.DAFTAR_ULANG
    elif p.status == StatusPendaftaran.MUNDUR:
        target = StatusCalon.TIDAK_TERTARIK
    elif p.status in STATUS_AKTIF:
        target = StatusCalon.MENDAFTAR
    else:
        return
    if p.calon.status != target:
        ubah_status_calon(p.calon, target, petugas=petugas, metode=RiwayatFollowUp.Metode.SISTEM,
                          hasil=f"Status pendaftaran {p.no_pendaftaran}: {p.get_status_display()}")


@transaction.atomic
def ubah_status_pendaftaran(p, status_baru, petugas=None, catatan="", jurusan_diterima=None, tgl_daftar_ulang=None):
    if status_baru not in TRANSISI.get(p.status, set()):
        raise ValidationError(f"Status tidak bisa diubah dari “{p.get_status_display()}” ke "
                              f"“{StatusPendaftaran(status_baru).label}”.")
    if status_baru == StatusPendaftaran.TERVERIFIKASI:
        belum = berkas_wajib_belum_valid(p)
        if belum:
            raise ValidationError("Tandai valid dulu berkas wajib: " + ", ".join(j.label for j in belum) + ".")
    if status_baru == StatusPendaftaran.DITERIMA:
        p.jurusan_diterima = jurusan_diterima or p.jurusan_diterima or p.jurusan_pilihan_1
    if status_baru == StatusPendaftaran.DAFTAR_ULANG:
        p.tgl_daftar_ulang = tgl_daftar_ulang or timezone.localdate()
    elif p.status == StatusPendaftaran.DAFTAR_ULANG:
        p.tgl_daftar_ulang = None
    lama = p.status
    p.status = status_baru
    p.save()
    RiwayatStatusPendaftaran.objects.create(pendaftaran=p, petugas=petugas, status_lama=lama, status_baru=status_baru,
                                            catatan=catatan)
    sinkron_calon(p, petugas=petugas)
    return p


def ringkasan_status(periode):
    return dict(Pendaftaran.objects.filter(periode=periode).values_list("status").annotate(n=Count("pk")))
