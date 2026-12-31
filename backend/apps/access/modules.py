"""Daftar fitur admin yang bisa dicentang di Hak Akses, beserta alamat API-nya.

Fitur admin baru = tambah satu Module di sini + halamannya di frontend/src/utils/access.js (kodenya wajib sama,
ada test). Alamat yang tidak terdaftar TIDAK PERNAH dijalankan sebagai admin: guru tetap memakai hak gurunya.
"""

import re
from dataclasses import dataclass

from rest_framework.permissions import SAFE_METHODS


@dataclass(frozen=True)
class Module:
    code: str
    label: str
    info: str
    paths: tuple  # semua method
    reads: tuple = ()  # hanya membaca: data pendukung halaman itu (mis. pilihan guru)
    group: str = ""
    # Sensitif: tidak ikut "Semua fitur admin" maupun kolom Admin bawaan, harus dicentang sendiri.
    explicit: bool = False

    def allows(self, method, path):
        patterns = self.paths + (self.reads if method in SAFE_METHODS else ())
        return any(re.match(pattern, path) for pattern in patterns)


DATA, LEARNING, EXAM, GRADES, SCHOOL = (
    "Data Sekolah",
    "Pembelajaran",
    "Ujian",
    "Nilai & Rapor",
    "Sekolah & Pengaturan",
)

MODULES = [
    Module(
        "pengguna",
        "Pengguna",
        "Akun guru & siswa, impor Excel, reset password, kartu akun (akun admin hanya bisa diubah admin berfitur penuh)",
        (r"users/",),
        group=DATA,
    ),
    Module(
        "masuk_sebagai",
        "Masuk sebagai Pengguna",
        "Membuka akun guru & siswa sekolah ini tanpa password (bukan akun admin, pimpinan, atau pemegang hak akses)",
        (r"auth/impersonate/",),
        group=DATA,
        explicit=True,
    ),
    Module(
        "kelas",
        "Ruang Kelas & Pengampu",
        "Kelas, wali kelas, siswa di kelas, dan guru pengampu",
        (r"classrooms/", r"teaching-assignments/"),
        (r"users/$",),
        DATA,
    ),
    Module("mapel", "Mata Pelajaran", "Daftar mapel sekolah", (r"subjects/",), group=DATA),
    Module(
        "tahun_ajaran",
        "Tahun Ajaran Baru",
        "Kenaikan kelas dan kelulusan",
        (r"academic-years/",),
        (r"rapor/promotion/hold-back/",),
        DATA,
    ),
    Module(
        "media",
        "Media Interaktif",
        "Mengelola semua media interaktif sekolah",
        (r"learning-media/", r"media-assets/", r"materials/\d+/media/"),
        group=LEARNING,
    ),
    Module(
        "jadwal",
        "Jadwal Pelajaran",
        "Jadwal semua kelas & guru, impor jadwal, beban mengajar",
        (r"timetable/",),
        (r"users/$",),
        LEARNING,
    ),
    Module(
        "presensi",
        "Rekap Presensi",
        "Kehadiran siswa semua kelas",
        (r"attendance/", r"sessions/\d+/attendance/"),
        group=LEARNING,
    ),
    Module(
        "ujian",
        "Jadwal Ujian & Bank Soal",
        "Jadwal, rekap soal & peserta, bank soal, pengawasan, panitia ujian",
        (r"assessments/", r"assessment-", r"exam-committee/"),
        (r"exam-events/", r"users/$"),
        EXAM,
    ),
    Module(
        "kartu_ujian",
        "Syarat & Kartu Ujian",
        "Acara ujian, kelayakan peserta, pengecualian, cetak kartu",
        (r"exam-events/", r"exam-requirements/"),
        (r"users/$",),
        EXAM,
    ),
    Module(
        "rapor",
        "Rapor & Buku Induk",
        "Semua isian rapor, buku induk, kelulusan (sebagai operator)",
        (r"rapor/",),
        group=GRADES,
    ),
    Module("laporan", "Laporan Nilai", "Rekap nilai semua kelas", (r"reports/", r"gradebook/"), group=GRADES),
    Module(
        "statistik",
        "Statistik Sekolah",
        "Grafik siswa, kehadiran, nilai",
        (r"dashboard/statistics/",),
        group=SCHOOL,
    ),
    Module("pembayaran", "Status Pembayaran", "Pelunasan siswa", (r"payments/",), group=SCHOOL),
    Module(
        "pengumuman",
        "Pengumuman Sekolah",
        "Menulis pengumuman untuk seluruh sekolah",
        (r"announcements/",),
        group=SCHOOL,
    ),
    Module(
        "identitas", "Identitas Sekolah", "Nama, logo, slogan, warna tema", (r"schools/\d+/$",), group=SCHOOL
    ),
    Module(
        "pengaturan",
        "Pengaturan Pembelajaran",
        "Aturan nilai, kuis, kategori mapel, kop surat (saklar fitur tetap Super Admin)",
        (
            r"school-settings/",
            r"school-features/",
            r"subject-categories/",
            r"subject-profiles/",
            r"grade-types/",
            r"class-modes/",
            r"monitoring/letterhead/",
        ),
        group=SCHOOL,
    ),
]
CODES = [module.code for module in MODULES]
EXPLICIT_CODES = [module.code for module in MODULES if module.explicit]
FULL_CODES = [code for code in CODES if code not in EXPLICIT_CODES]


def is_full_access(codes):
    """Sama dengan admin penuh? Fitur sensitif tidak dihitung."""
    return set(FULL_CODES) <= set(codes)


# Dibaca hampir semua halaman admin; hanya data dasar sekolah.
COMMON_READS = (r"classrooms/", r"subjects/", r"teaching-assignments/", r"dashboard/$", r"dashboard/live/$")


# Alamat di dalam fitur yang tetap dibaca semua akun (menu, kop surat, papan pengumuman, cek keaslian rapor).
SHARED_READS = (
    r"school-settings/effective/$",
    r"exam-committee/access/$",
    r"rapor/access/$",
    r"rapor/verify/",
    r"announcements/",
    r"class-modes/",
    r"schools/\d+/$",
    r"monitoring/letterhead/$",
)
# Jabatan menentukan hak akses, jadi admin yang dibatasi tidak boleh membagikannya.
FULL_ADMIN_ONLY = (r"monitoring/leaders/",)


def closed_for_admin(codes, method, path):
    """Apakah `path` tertutup bagi admin sekolah yang hanya punya `codes`. Alamat di luar daftar fitur tidak
    dibatasi (mis. obrolan, profil)."""

    def matches(patterns):
        return any(re.match(pattern, path) for pattern in patterns)

    if is_full_access(codes):
        return False
    if matches(FULL_ADMIN_ONLY):
        return True
    if method in SAFE_METHODS and matches(COMMON_READS + SHARED_READS):
        return False
    if any(module.code in codes and module.allows(method, path) for module in MODULES):
        return False
    return any(matches(module.paths) for module in MODULES)


def runs_as_admin(codes, method, path):
    """Apakah permintaan ke `path` (tanpa /api/) dijalankan sebagai admin untuk pemilik `codes`."""
    if not codes:
        return False
    if method in SAFE_METHODS and any(re.match(pattern, path) for pattern in COMMON_READS):
        return True
    return any(module.code in codes and module.allows(method, path) for module in MODULES)
