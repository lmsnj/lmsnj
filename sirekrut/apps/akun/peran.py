"""
Pemetaan peran → izin Django (Groups).

Disinkronkan otomatis setiap `migrate` (sinyal post_migrate). Saat app baru
ditambahkan di tahap berikutnya, cukup tambahkan model/izinnya di sini.
"""
from .models import NAMA_GRUP, Peran

AKSI_PENUH = ("view", "add", "change", "delete")

# Model operasional per app yang dikelola staf sekolah
MODEL_SEKOLAH = {
    "sekolah": ["perioderekrutmen", "jurusan", "kuotajurusan", "gelombang"],
    "rencana": ["targetbulanan", "targetsumber", "tugas"],
    "promosi": ["sekolahasal", "sumber", "kontenpromosi", "fotogaleri", "testimoni", "faq"],
    "calon": ["calon", "riwayatfollowup"],
    "referensi": ["perekrut", "pendaftaranperekrut"],
    "acara": ["acara", "pesertaacara"],
    "pendaftaran": ["pendaftaran", "berkaspendaftaran", "riwayatstatuspendaftaran"],
    "notifikasi": ["templatepesan", "logpesan"],
}

# Insentif = uang: tidak untuk Anggota; Kepala Sekolah hanya melihat.
MODEL_INSENTIF = {
    "insentif": ["skemainsentif", "aturaninsentif", "bonuscapaian", "jejakreferensi", "klaiminsentif", "buktiklaim",
                 "pencairaninsentif"],
}
IZIN_SETUJUI_INSENTIF = {("insentif", "setujui_klaim")}

# Izin khusus (Meta.permissions)
IZIN_IMPORT_EXPORT = {("calon", "import_calon"), ("calon", "export_calon")}
IZIN_LAPORAN = {("calon", "lihat_laporan")}
IZIN_ATUR_WA = {("notifikasi", "atur_wa")}

# Model global yang hanya dikelola Super Admin
MODEL_GLOBAL = {
    "rencana": ["templatepetajalan", "templatetugas"],
}


def _izin(aksi, model_map):
    return {(app, f"{a}_{m}") for app, models in model_map.items() for m in models for a in aksi}


IZIN_PERAN = {
    # Super Admin: semua izin app lokal + kelola user (lihat juga is_super_admin)
    Peran.SUPER_ADMIN: _izin(AKSI_PENUH, MODEL_SEKOLAH)
    | _izin(AKSI_PENUH, MODEL_GLOBAL)
    | {("sekolah", f"{a}_sekolah") for a in AKSI_PENUH}
    | {("akun", f"{a}_profil") for a in AKSI_PENUH}
    | IZIN_IMPORT_EXPORT
    | IZIN_LAPORAN
    | IZIN_ATUR_WA
    | _izin(AKSI_PENUH, MODEL_INSENTIF) | IZIN_SETUJUI_INSENTIF,
    # Ketua Humas / Admin Sekolah: kelola semua data sekolahnya
    Peran.ADMIN_SEKOLAH: _izin(AKSI_PENUH, MODEL_SEKOLAH) | {("sekolah", "view_sekolah")} | IZIN_IMPORT_EXPORT | IZIN_LAPORAN
    | IZIN_ATUR_WA
    | _izin(AKSI_PENUH, MODEL_INSENTIF) | IZIN_SETUJUI_INSENTIF
    | {("akun", "view_profil"), ("akun", "add_profil"), ("akun", "change_profil"), ("akun", "delete_profil")},
    # Kepala Sekolah: hanya lihat (read-only)
    Peran.KEPALA_SEKOLAH: _izin(("view",), MODEL_SEKOLAH) | {("sekolah", "view_sekolah")} | IZIN_LAPORAN
    | _izin(("view",), MODEL_INSENTIF),
    # Anggota tim / panitia: lihat data acuan. Status/catatan/bukti tugas yang
    # ditugaskan kepadanya boleh diubah (dicek per objek di rencana.views).
    # Anggota juga menginput & mem-follow-up calon (SPEC bag. 6).
    Peran.ANGGOTA: _izin(("view",), MODEL_SEKOLAH)
    | {("sekolah", "view_sekolah")}
    | {("calon", "add_calon"), ("calon", "change_calon"), ("calon", "add_riwayatfollowup")}
    # ... dan menjadi panitia acara: mencatat kehadiran & WA terima kasih.
    | {("acara", "add_pesertaacara"), ("acara", "change_pesertaacara")}
    # ... dan panitia pendaftaran: verifikasi berkas, ubah status, catat daftar ulang.
    | {("pendaftaran", "change_pendaftaran"), ("pendaftaran", "change_berkaspendaftaran")},
    # Perekrut: tanpa izin data sekolah; hanya portal "Siswa Bawaan Saya" (dicek per objek).
    Peran.PEREKRUT: set(),
}


def sinkron_grup_peran(**kwargs):
    from django.contrib.auth.models import Group, Permission

    for peran, pasangan in IZIN_PERAN.items():
        grup, _ = Group.objects.get_or_create(name=NAMA_GRUP[peran])
        izin = [
            p
            for p in Permission.objects.select_related("content_type").filter(
                content_type__app_label__in={app for app, _ in pasangan}
            )
            if (p.content_type.app_label, p.codename) in pasangan
        ]
        grup.permissions.set(izin)
