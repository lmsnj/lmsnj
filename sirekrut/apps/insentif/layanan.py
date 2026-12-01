"""Aturan bisnis insentif: jejak atribusi, sinkron klaim, hitung nominal, bukti, persetujuan bertahap, pencairan."""
import datetime
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.calon.models import STATUS_PENDAFTAR, StatusCalon

from .models import (
    STATUS_TERHITUNG, STATUS_TERKUNCI, Dasar, JejakReferensi, KebijakanPJ, KlaimInsentif, PencairanInsentif, Pemicu,
    PersetujuanKlaim, SkemaInsentif, StatusKlaim,
)


def rp(n):
    return f"Rp{int(n or 0):,}".replace(",", ".")


# ----------------------------------------------------------------- jejak atribusi


def catat_jejak(calon, perekrut, kanal, petugas=None, keterangan=""):
    """Catat bahwa calon tercatat bersama perekrut. Tidak menggandakan kanal yang sama."""
    if calon is None or perekrut is None:
        return None
    if JejakReferensi.objects.filter(calon=calon, perekrut=perekrut, kanal=kanal).exists():
        return None
    return JejakReferensi.objects.create(calon=calon, perekrut=perekrut, kanal=kanal, petugas=petugas,
                                         keterangan=keterangan[:200])


# ----------------------------------------------------------------- siapa berhak


def skema_periode(periode_id):
    return SkemaInsentif.objects.filter(periode_id=periode_id).first()


def skema_aktif(periode):
    s = skema_periode(periode.pk)
    return s if s and s.is_aktif else None


def pj_sekolah_asal(calon):
    """PJ (guru BK/kontak) untuk sekolah asal calon di periode yang sama."""
    if not calon.sekolah_asal_id:
        return None
    from apps.referensi.models import Perekrut

    return Perekrut.objects.filter(periode_id=calon.periode_id, sekolah_asal_id=calon.sekolah_asal_id,
                                   is_aktif=True).first()


def perekrut_berhak(calon, skema=None):
    """[(perekrut, dasar)] yang berhak atas calon ini menurut kebijakan skema."""
    skema = skema if skema is not None else skema_periode(calon.periode_id)
    hasil = []
    if calon.perekrut_id:
        hasil.append((calon.perekrut, Dasar.PEREKRUT))
    kebijakan = skema.kebijakan_pj if skema else KebijakanPJ.TANPA_PEREKRUT
    pj = pj_sekolah_asal(calon)
    if pj and kebijakan != KebijakanPJ.NONAKTIF and pj.pk != calon.perekrut_id:
        if kebijakan == KebijakanPJ.SELALU or not calon.perekrut_id:
            hasil.append((pj, Dasar.PJ_SEKOLAH))
    return hasil


def _pendaftaran(calon):
    return getattr(calon, "pendaftaran", None)


def pemicu_tercapai(calon, pemicu):
    from apps.pendaftaran.models import StatusPendaftaran

    if pemicu == Pemicu.MENDAFTAR:
        return calon.status in STATUS_PENDAFTAR
    if pemicu == Pemicu.DITERIMA:
        p = _pendaftaran(calon)
        return calon.status == StatusCalon.DAFTAR_ULANG or bool(
            p and p.status in (StatusPendaftaran.DITERIMA, StatusPendaftaran.DAFTAR_ULANG))
    return calon.status == StatusCalon.DAFTAR_ULANG


def siswa_mundur(calon):
    from apps.pendaftaran.models import StatusPendaftaran

    p = _pendaftaran(calon)
    return calon.status == StatusCalon.TIDAK_TERTARIK or bool(
        p and p.status in (StatusPendaftaran.MUNDUR, StatusPendaftaran.DITOLAK))


# ----------------------------------------------------------------- sinkron & hitung


def _perbarui_status(klaim, calon, pemicu):
    if klaim.status == StatusKlaim.DITOLAK:
        return  # keputusan penolakan tidak diubah otomatis
    if klaim.is_terkunci:
        if klaim.status == StatusKlaim.DISETUJUI and siswa_mundur(calon):
            klaim.status = StatusKlaim.BATAL
            klaim.catatan_verifikasi = (klaim.catatan_verifikasi + "\nDibatalkan otomatis: siswa mundur/ditolak.").strip()
        return
    if pemicu_tercapai(calon, pemicu) and not siswa_mundur(calon):
        if klaim.status in (StatusKlaim.MENUNGGU_SYARAT, StatusKlaim.BATAL):
            klaim.status = StatusKlaim.SIAP
        klaim.tgl_pemicu = klaim.tgl_pemicu or timezone.localdate()
    else:
        klaim.status = StatusKlaim.BATAL if siswa_mundur(calon) else StatusKlaim.MENUNGGU_SYARAT
        klaim.tgl_pemicu = None
        reset_persetujuan(klaim, "Syarat siswa berubah")


def sinkron_klaim(calon):
    """Dipanggil setiap Calon/Pendaftaran/PJ berubah. Membuat/memperbarui klaim semua pihak yang berhak."""
    skema = skema_periode(calon.periode_id)
    pemicu = skema.pemicu if skema else Pemicu.DAFTAR_ULANG
    berhak = perekrut_berhak(calon, skema)
    if calon.perekrut_id and not JejakReferensi.objects.filter(calon=calon, perekrut_id=calon.perekrut_id).exists():
        catat_jejak(calon, calon.perekrut, JejakReferensi.Kanal.MANUAL, keterangan="Tercatat tanpa jejak link")
    disentuh = set()
    for perekrut, dasar in berhak:
        klaim = KlaimInsentif.objects.filter(calon=calon, perekrut=perekrut).first() or KlaimInsentif(
            calon=calon, periode_id=calon.periode_id, perekrut=perekrut)
        klaim.dasar = dasar if not klaim.is_terkunci else klaim.dasar
        _perbarui_status(klaim, calon, pemicu)
        klaim.save()
        disentuh.add(perekrut.pk)
    for klaim in KlaimInsentif.objects.filter(calon=calon).exclude(perekrut_id__in=disentuh).select_related("perekrut"):
        if not klaim.is_terkunci and klaim.status not in (StatusKlaim.BATAL, StatusKlaim.DITOLAK):
            klaim.status = StatusKlaim.BATAL
            klaim.rincian = "Tidak lagi tercatat sebagai pembawa siswa ini."
            klaim.save()
            reset_persetujuan(klaim, "Pembawa berubah")
        disentuh.add(klaim.perekrut_id)
    from apps.referensi.models import Perekrut

    for p in Perekrut.objects.filter(pk__in=disentuh):
        hitung_ulang_perekrut(p)


def sinkron_calon_sekolah_asal(periode_id, sekolah_asal_ids):
    from apps.calon.models import Calon

    ids = [i for i in sekolah_asal_ids if i]
    for c in Calon.objects.filter(periode_id=periode_id, sekolah_asal_id__in=ids).select_related("perekrut"):
        sinkron_klaim(c)


def sinkron_periode(periode):
    """Setelah kebijakan skema berubah: sinkron semua calon yang mungkin berhak."""
    from django.db.models import Q

    from apps.calon.models import Calon
    from apps.referensi.models import Perekrut

    sa = Perekrut.objects.filter(periode=periode, sekolah_asal__isnull=False).values_list("sekolah_asal_id", flat=True)
    for c in Calon.objects.filter(periode=periode).filter(
            Q(perekrut__isnull=False) | Q(sekolah_asal_id__in=list(sa)) | Q(klaim_insentif__isnull=False)).distinct():
        sinkron_klaim(c)


def _aturan_cocok(skema, klaim):
    p = _pendaftaran(klaim.calon)
    jurusan_id = (p.jurusan_efektif.pk if p and p.jurusan_efektif else None) or klaim.calon.jurusan_minat_1_id
    gelombang_id = p.gelombang_id if p else None
    cocok = [a for a in skema.aturan.select_related("jurusan", "gelombang").all()
             if (not a.jurusan_id or a.jurusan_id == jurusan_id)
             and (not a.gelombang_id or a.gelombang_id == gelombang_id)
             and (not a.kategori or a.kategori == klaim.perekrut.kategori)
             and (not a.dasar or a.dasar == klaim.dasar)]
    return max(cocok, key=lambda a: (a.tingkat_spesifik, a.nominal), default=None)


def hitung_ulang_perekrut(perekrut):
    """Hitung nominal semua klaim perekrut yang belum dikunci (urutan menentukan bonus capaian).
    Klaim yang sudah disetujui sebagian (ada tahap yang setuju) tidak diubah nominalnya."""
    skema = skema_aktif(perekrut.periode)
    klaim_semua = list(KlaimInsentif.objects.filter(perekrut=perekrut)
                       .select_related("calon", "calon__pendaftaran", "perekrut").order_by("tgl_pemicu", "pk"))
    sebagian = set(PersetujuanKlaim.objects.filter(klaim__perekrut=perekrut, aktif=True)
                   .values_list("klaim_id", flat=True))
    bonus = list(skema.bonus.all()) if skema else []
    urutan = 0
    for k in klaim_semua:
        terhitung = k.status in STATUS_TERHITUNG
        if terhitung:
            urutan += 1
        if k.is_terkunci or k.pk in sebagian:
            continue
        if skema is None:
            dasar, tambah, rincian = 0, 0, "Skema insentif belum diatur/aktif."
        elif perekrut.kategori in (skema.kategori_dikecualikan or []):
            dasar, tambah, rincian = 0, 0, f"Kategori {perekrut.get_kategori_display()} tidak mendapat insentif."
        elif k.status in (StatusKlaim.BATAL, StatusKlaim.DITOLAK):
            dasar, tambah, rincian = 0, 0, k.rincian if k.status == StatusKlaim.BATAL and k.rincian else k.get_status_display()
        else:
            aturan = _aturan_cocok(skema, k)
            dasar = aturan.nominal if aturan else skema.nominal_dasar
            bagian = [f"{rp(dasar)} ({'aturan ' + aturan.label if aturan else 'nominal dasar'})"]
            tambah = 0
            if terhitung:
                for b in bonus:
                    if (b.jenis == b.Jenis.PER_SISWA and urutan >= b.jumlah_minimal) or (
                            b.jenis == b.Jenis.SEKALI and urutan == b.jumlah_minimal):
                        tambah += b.nominal
                        bagian.append(f"+{rp(b.nominal)} (bonus siswa ke-{urutan})")
            else:
                bagian.append("perkiraan, menunggu syarat")
            rincian = " ".join(bagian)
        if (k.nominal_dasar, k.nominal_bonus, k.rincian) != (dasar, tambah, rincian[:300]):
            KlaimInsentif.objects.filter(pk=k.pk).update(nominal_dasar=dasar, nominal_bonus=tambah,
                                                         rincian=rincian[:300])


def hitung_ulang_periode(periode):
    from apps.referensi.models import Perekrut

    for p in Perekrut.objects.filter(periode=periode):
        hitung_ulang_perekrut(p)


# ----------------------------------------------------------------- bukti


@dataclass
class Indikator:
    hasil: str  # "ok" | "peringatan" | "gagal" | "menunggu"
    judul: str
    keterangan: str


def _indikator_pj(klaim):
    from apps.pendaftaran.models import BerkasPendaftaran

    calon, hasil = klaim.calon, []
    sa = klaim.perekrut.sekolah_asal
    if sa and calon.sekolah_asal_id == sa.pk:
        hasil.append(Indikator("ok", "Asal sekolah cocok",
                               f"Siswa tercatat dari {sa.nama}; {klaim.perekrut.nama} adalah PJ sekolah tersebut."))
    else:
        hasil.append(Indikator("gagal", "Asal sekolah tidak cocok",
                               "Asal sekolah siswa sudah berubah / bukan sekolah PJ ini."))
    p = _pendaftaran(calon)
    ijazah = p and p.berkas.filter(jenis=BerkasPendaftaran.Jenis.IJAZAH).first()
    if ijazah and ijazah.status_verifikasi == BerkasPendaftaran.StatusVerifikasi.VALID:
        hasil.append(Indikator("ok", "Ijazah/SKL terverifikasi", "Bukti asal sekolah dari dokumen resmi sudah valid."))
    elif p and p.asal_sekolah and sa and p.asal_sekolah.strip().lower() == sa.nama.strip().lower():
        hasil.append(Indikator("ok", "Formulir pendaftaran", f"Asal sekolah di formulir: {p.asal_sekolah}."))
    else:
        hasil.append(Indikator("menunggu", "Dokumen asal sekolah",
                               "Belum ada ijazah/SKL terverifikasi. Cek saat daftar ulang."))
    lain = KlaimInsentif.objects.filter(calon=calon).exclude(pk=klaim.pk).exclude(
        status__in=[StatusKlaim.BATAL, StatusKlaim.DITOLAK]).select_related("perekrut")
    if lain:
        hasil.append(Indikator("peringatan", "Siswa juga punya perekrut lain",
                               "Juga diklaim: " + ", ".join(k.perekrut.nama for k in lain)
                               + " (kebijakan skema: PJ & perekrut sama-sama dapat)."))
    return hasil


def _indikator_perekrut(klaim):
    calon, perekrut, hasil = klaim.calon, klaim.perekrut, []
    jejak = list(JejakReferensi.objects.filter(calon=calon).select_related("perekrut", "petugas"))
    milik = [j for j in jejak if j.perekrut_id == perekrut.pk]
    digital = [j for j in milik if j.is_digital]
    if digital:
        j = digital[0]
        hasil.append(Indikator("ok", "Jejak link/QR perekrut",
                               f"{j.get_kanal_display()} pada {timezone.localtime(j.waktu):%d/%m/%Y %H:%M}."))
    elif milik:
        j = milik[0]
        hasil.append(Indikator("peringatan", "Tanpa jejak link/QR",
                               f"Hanya tercatat lewat: {j.get_kanal_display().lower()}"
                               + (f" oleh {j.petugas.get_full_name() or j.petugas.username}" if j.petugas_id else "")
                               + ". Perlu bukti lain (konfirmasi orang tua/unggahan)."))
    lain = sorted({j.perekrut.nama for j in jejak if j.perekrut_id != perekrut.pk})
    if lain:
        hasil.append(Indikator("peringatan", "Diklaim lebih dari satu perekrut",
                               "Juga tercatat bersama: " + ", ".join(lain) + ". Tentukan yang paling awal & dikonfirmasi orang tua."))
    if milik and calon.created_at and milik[0].waktu - calon.created_at > datetime.timedelta(hours=1):
        hasil.append(Indikator("peringatan", "Sudah terdata sebelum perekrut",
                               f"Calon terdata {timezone.localtime(calon.created_at):%d/%m/%Y}"
                               + (f" lewat {calon.sumber.nama}" if calon.sumber_id else "")
                               + f", perekrut baru tercatat {timezone.localtime(milik[0].waktu):%d/%m/%Y}."))
    no_perekrut = perekrut.no_wa
    if no_perekrut and no_perekrut in (calon.no_wa_wali, calon.no_wa_siswa):
        hasil.append(Indikator("peringatan", "No. WA perekrut = keluarga siswa",
                               "Perekrut memakai nomor yang sama dengan wali/siswa (kemungkinan mendaftarkan anak sendiri)."))
    return hasil


def indikator_bukti(klaim):
    calon, perekrut = klaim.calon, klaim.perekrut
    skema = skema_periode(klaim.periode_id)
    hasil = _indikator_pj(klaim) if klaim.dasar == Dasar.PJ_SEKOLAH else _indikator_perekrut(klaim)
    if klaim.konfirmasi == KlaimInsentif.Konfirmasi.YA:
        hasil.append(Indikator("ok", "Dibenarkan orang tua",
                               f"Dijawab {timezone.localtime(klaim.konfirmasi_pada):%d/%m/%Y %H:%M}."))
    elif klaim.konfirmasi == KlaimInsentif.Konfirmasi.TIDAK:
        hasil.append(Indikator("gagal", "Dibantah orang tua",
                               "Orang tua menjawab bukan diajak/diarahkan orang ini"
                               + (f": “{klaim.konfirmasi_catatan}”" if klaim.konfirmasi_catatan else "") + "."))
    else:
        hasil.append(Indikator("menunggu", "Konfirmasi orang tua",
                               "Belum dijawab" + (" (link sudah dikirim)." if klaim.konfirmasi_dikirim_pada else ".")))
    n_bukti = klaim.bukti.count()
    if n_bukti:
        hasil.append(Indikator("ok", "Bukti unggahan", f"{n_bukti} berkas (foto/tangkapan layar/surat) terlampir."))
    if klaim.status == StatusKlaim.MENUNGGU_SYARAT:
        syarat = skema.get_pemicu_display().split(" (")[0].lower() if skema else "daftar ulang"
        hasil.append(Indikator("menunggu", "Syarat siswa", f"Siswa belum {syarat}."))
    elif klaim.tgl_pemicu and skema:
        boleh = klaim.tgl_pemicu + datetime.timedelta(days=skema.masa_tunggu_hari)
        if boleh > timezone.localdate():
            hasil.append(Indikator("menunggu", "Masa tunggu", f"Bisa disetujui mulai {boleh:%d/%m/%Y}."))
        else:
            hasil.append(Indikator("ok", "Syarat & masa tunggu", f"Syarat tercapai {klaim.tgl_pemicu:%d/%m/%Y}."))
    if siswa_mundur(calon):
        hasil.append(Indikator("gagal", "Siswa mundur/ditolak", "Siswa tidak melanjutkan pendaftaran."))
    return hasil


def kekuatan_bukti(indikator):
    judul_ok = {i.judul for i in indikator if i.hasil == "ok"}
    if any(i.hasil == "gagal" for i in indikator):
        return "lemah", "Ada bukti yang membantah. Sebaiknya ditolak atau diselidiki."
    kuat = {"Jejak link/QR perekrut", "Dibenarkan orang tua", "Ijazah/SKL terverifikasi"} & judul_ok
    ragu = any(i.hasil == "peringatan" for i in indikator)
    if len(kuat) >= 2 and not ragu:
        return "kuat", "Beberapa bukti kuat saling menguatkan."
    if kuat and not ragu:
        return "kuat", "Ada bukti kuat dan tidak ada tanda yang meragukan."
    if kuat or {"Bukti unggahan", "Asal sekolah cocok", "Formulir pendaftaran"} & judul_ok:
        return "sedang", "Ada bukti, tetapi masih perlu dicek (dokumen/konfirmasi orang tua)."
    return "lemah", "Belum ada bukti kuat. Kirim link konfirmasi ke orang tua atau minta bukti."


# ----------------------------------------------------------------- persetujuan bertahap


@dataclass
class Tahap:
    """Tahap yang berlaku untuk satu klaim (tahap=None → tahap bawaan: Ketua Humas/Admin)."""
    tahap: object
    nama: str
    keputusan: object = None  # PersetujuanKlaim aktif, bila sudah diputuskan


def tahap_berlaku(klaim, skema=None):
    skema = skema if skema is not None else skema_periode(klaim.periode_id)
    daftar = [t for t in (skema.tahap.prefetch_related("pengguna") if skema else [])
              if t.nominal_minimal <= klaim.nominal] if skema else []
    keputusan = list(klaim.persetujuan.filter(aktif=True).select_related("petugas"))
    if not daftar:
        k = next((x for x in keputusan if x.tahap_id is None), None)
        return [Tahap(None, "Persetujuan Ketua Humas/Admin", k)]
    return [Tahap(t, t.nama, next((x for x in keputusan if x.tahap_id == t.pk), None)) for t in daftar]


def tahap_berikutnya(klaim):
    return next((t for t in tahap_berlaku(klaim) if t.keputusan is None), None)


def boleh_memutuskan(user, klaim, tahap=None):
    """User boleh memutuskan tahap yang sedang berjalan? (satu orang hanya satu tahap per klaim)"""
    from apps.core.tenant import is_super_admin

    if klaim.status != StatusKlaim.SIAP or not user.is_authenticated:
        return False
    if klaim.perekrut.user_id and klaim.perekrut.user_id == user.pk:
        return False  # tidak boleh memutuskan klaim milik sendiri
    tahap = tahap or tahap_berikutnya(klaim)
    if tahap is None:
        return False
    sudah = klaim.persetujuan.filter(aktif=True, petugas=user).exists()
    if sudah and len(tahap_berlaku(klaim)) > 1:
        return False
    if is_super_admin(user):
        return True
    if tahap.tahap is None:
        return user.has_perm("insentif.setujui_klaim")
    profil = getattr(user, "profil", None)
    if profil is None or profil.sekolah_id != klaim.sekolah_id:
        return False
    return bool((tahap.tahap.peran and profil.peran == tahap.tahap.peran)
                or tahap.tahap.pengguna.filter(pk=user.pk).exists())


def masalah_persetujuan(klaim, catatan=""):
    """Daftar alasan klaim belum boleh disetujui (kosong = boleh)."""
    skema = skema_periode(klaim.periode_id)
    masalah = []
    if klaim.status != StatusKlaim.SIAP:
        masalah.append(f"Status klaim “{klaim.get_status_display()}”, bukan Siap diverifikasi.")
    if skema is None or not skema.is_aktif:
        masalah.append("Skema insentif periode ini belum aktif.")
        return masalah
    if klaim.tgl_pemicu and klaim.tgl_pemicu + datetime.timedelta(days=skema.masa_tunggu_hari) > timezone.localdate():
        masalah.append("Masa tunggu belum lewat.")
    if klaim.konfirmasi == KlaimInsentif.Konfirmasi.TIDAK:
        masalah.append("Orang tua membantah. Klaim tidak bisa disetujui.")
    elif (skema.wajib_konfirmasi_wali and klaim.dasar == Dasar.PEREKRUT
          and klaim.konfirmasi != KlaimInsentif.Konfirmasi.YA and not catatan.strip()):
        masalah.append("Orang tua belum mengonfirmasi. Tulis alasan bila tetap ingin menyetujui.")
    if klaim.dasar == Dasar.PJ_SEKOLAH and klaim.perekrut.sekolah_asal_id != klaim.calon.sekolah_asal_id:
        masalah.append("Asal sekolah siswa tidak cocok dengan sekolah PJ.")
    return masalah


def reset_persetujuan(klaim, alasan):
    if klaim.pk and klaim.persetujuan.filter(aktif=True).update(aktif=False):
        klaim.catatan_verifikasi = (klaim.catatan_verifikasi + f"\nPersetujuan diulang: {alasan}.").strip()


@transaction.atomic
def setujui_klaim(klaim, petugas, catatan=""):
    """Setujui tahap yang sedang berjalan. Klaim menjadi Disetujui setelah semua tahap yang berlaku setuju."""
    klaim = KlaimInsentif.objects.select_for_update().get(pk=klaim.pk)
    masalah = masalah_persetujuan(klaim, catatan)
    if masalah:
        raise ValidationError(masalah)
    if not PersetujuanKlaim.objects.filter(klaim=klaim, aktif=True).exists():
        hitung_ulang_perekrut(klaim.perekrut)  # nominal final sebelum tahap pertama
        klaim.refresh_from_db()
    tahap = tahap_berikutnya(klaim)
    if not boleh_memutuskan(petugas, klaim, tahap):
        raise ValidationError(f"Anda tidak berwenang memutuskan tahap “{tahap.nama if tahap else '-'}” "
                              "(atau sudah memutuskan tahap lain pada klaim ini).")
    PersetujuanKlaim.objects.create(klaim=klaim, tahap=tahap.tahap, nama_tahap=tahap.nama, petugas=petugas,
                                    keputusan=PersetujuanKlaim.Keputusan.SETUJU, catatan=catatan.strip())
    if tahap_berikutnya(klaim) is None:
        klaim.status = StatusKlaim.DISETUJUI
        klaim.diverifikasi_oleh, klaim.diverifikasi_pada = petugas, timezone.now()
    klaim.catatan_verifikasi = (klaim.catatan_verifikasi + (f"\n{tahap.nama}: {catatan.strip()}" if catatan.strip()
                                                             else "")).strip()
    klaim.save()
    return klaim


@transaction.atomic
def tolak_klaim(klaim, petugas, catatan):
    if klaim.status == StatusKlaim.DIBAYAR:
        raise ValidationError("Klaim yang sudah dibayar tidak bisa ditolak.")
    if not catatan.strip():
        raise ValidationError("Tulis alasan penolakan (akan terlihat oleh perekrut).")
    tahap = tahap_berikutnya(klaim)
    if klaim.status == StatusKlaim.SIAP and not boleh_memutuskan(petugas, klaim, tahap) and not \
            petugas.has_perm("insentif.setujui_klaim"):
        raise ValidationError("Anda tidak berwenang memutuskan klaim ini.")
    PersetujuanKlaim.objects.create(klaim=klaim, tahap=tahap.tahap if tahap else None,
                                    nama_tahap=tahap.nama if tahap else "Penolakan", petugas=petugas,
                                    keputusan=PersetujuanKlaim.Keputusan.TOLAK, catatan=catatan.strip())
    klaim.status = StatusKlaim.DITOLAK
    klaim.diverifikasi_oleh, klaim.diverifikasi_pada = petugas, timezone.now()
    klaim.catatan_verifikasi = catatan.strip()
    klaim.save()
    hitung_ulang_perekrut(klaim.perekrut)
    return klaim


@transaction.atomic
def buka_kembali_klaim(klaim, petugas):
    """Kembalikan keputusan (disetujui/ditolak) agar diverifikasi ulang dari tahap pertama."""
    if klaim.status not in (StatusKlaim.DISETUJUI, StatusKlaim.DITOLAK):
        raise ValidationError("Hanya klaim disetujui/ditolak yang bisa dibuka kembali.")
    reset_persetujuan(klaim, f"dibuka kembali oleh {petugas.username} {timezone.localtime():%d/%m/%Y %H:%M}")
    klaim.status = StatusKlaim.MENUNGGU_SYARAT
    klaim.save()
    sinkron_klaim(klaim.calon)
    klaim.refresh_from_db()
    return klaim


@transaction.atomic
def catat_pencairan(perekrut, klaim_list, petugas, metode, tanggal=None, keterangan="", bukti=None):
    klaim_list = [k for k in klaim_list if k.perekrut_id == perekrut.pk]
    if not klaim_list:
        raise ValidationError("Pilih minimal satu klaim yang sudah disetujui.")
    if any(k.status != StatusKlaim.DISETUJUI for k in klaim_list):
        raise ValidationError("Hanya klaim berstatus Disetujui yang bisa dicairkan.")
    pc = PencairanInsentif.objects.create(
        periode=perekrut.periode, perekrut=perekrut, total=sum(k.nominal for k in klaim_list), metode=metode,
        tanggal=tanggal or timezone.localdate(), keterangan=keterangan, petugas=petugas)
    if bukti:
        pc.bukti = bukti
        pc.save(update_fields=["bukti"])
    KlaimInsentif.objects.filter(pk__in=[k.pk for k in klaim_list]).update(status=StatusKlaim.DIBAYAR, pencairan=pc)
    return pc


def ringkasan(qs):
    from django.db.models import Count, Sum

    data = {s: {"n": 0, "total": 0} for s in StatusKlaim.values}
    for r in qs.values("status").annotate(n=Count("pk"), dasar=Sum("nominal_dasar"), bonus=Sum("nominal_bonus")):
        data[r["status"]] = {"n": r["n"], "total": (r["dasar"] or 0) + (r["bonus"] or 0)}
    return data


def pesan_konfirmasi(klaim, link):
    sekolah = klaim.calon.sekolah
    siapa = klaim.perekrut.nama
    if klaim.dasar == Dasar.PJ_SEKOLAH and klaim.perekrut.sekolah_asal_id:
        siapa += f" ({klaim.perekrut.sekolah_asal.nama})"
    return (f"Assalamu'alaikum Bapak/Ibu {klaim.calon.nama_wali or ''}. Kami panitia SPMB {sekolah.nama}. "
            f"Mohon bantuan konfirmasi singkat: apakah Ananda {klaim.calon.nama_depan} mendaftar atas ajakan/arahan "
            f"{siapa}? Silakan klik: {link} (cukup satu klik). Terima kasih.")


__all__ = ["catat_jejak", "sinkron_klaim", "hitung_ulang_perekrut", "indikator_bukti", "kekuatan_bukti",
           "setujui_klaim", "tolak_klaim", "catat_pencairan", "STATUS_TERKUNCI"]
