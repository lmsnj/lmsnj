"""Daftar semua pengaturan pembelajaran dan saklar fitur beserta nilai bawaan sistem.

Fitur baru cukup menambah satu `Setting` di sini (tanpa kolom/tabel baru). Nilai bawaan dipakai
selama sekolah belum mengubahnya, jadi sekolah baru langsung punya paket pengaturan lengkap.

Jenis isian (`kind`) dan bentuk nilainya:
- int      : bilangan bulat antara `min` dan `max`
- choice   : salah satu `options`
- bool     : true / false
- multi    : daftar berisi sebagian `options` (minimal satu)
- bands    : [{"label", "min"}] urut dari batas tertinggi, batas terakhir 0 (predikat, status)
- weights  : [{"label", "weight"}] jumlah bobot 100; `fixed` = label tidak boleh diubah
- fields   : {nama: angka} dengan batas per nama (`fields`)
- mode     : kode mode kelas yang aktif di tabel ClassMode (pilihan dibaca dari database)
- indicators: [{"code", "weight", "target"?}] indikator dari `INDICATORS` (dipilih bebas, tidak boleh
            ganda), jumlah bobot 100; `target` hanya untuk indikator berjenis hitungan
"""

from dataclasses import dataclass, field

from rest_framework.exceptions import ValidationError

from apps.common.appearance import DEFAULT_FONT, DEFAULT_STYLE, FONT_CHOICES, STYLE_CHOICES

from .models import ClassMode, Scope

S, C, M, K = Scope.SCHOOL, Scope.CATEGORY, Scope.SUBJECT, Scope.CLASSROOM

# Tab di halaman Pengaturan Pembelajaran (urutan tampil).
GROUPS = [
    ("umum", "Umum"),
    ("kategori", "Kategori Mapel"),
    ("penilaian", "Penilaian"),
    ("kuis_qr", "Kuis QR"),
    ("lkpd", "LKPD"),
    ("monitoring", "Monitoring"),
    ("ujian", "Jadwal Ujian"),
]


@dataclass(frozen=True)
class Setting:
    key: str
    group: str
    label: str
    kind: str
    default: object
    scopes: tuple = (S,)
    help: str = ""
    options: tuple = ()  # (nilai, label) untuk choice & multi
    min: int = 0
    max: int = 100
    unit: str = ""
    fixed: bool = False  # weights: label tetap
    fields: tuple = ()  # fields: (nama, label, min, max, satuan)

    def as_dict(self):
        data = {
            "key": self.key,
            "group": self.group,
            "label": self.label,
            "kind": self.kind,
            "default": self.default,
            "scopes": list(self.scopes),
            "help": self.help,
        }
        if self.options:
            data["options"] = [{"value": v, "label": label} for v, label in self.options]
        if self.kind == "mode":
            data["options"] = mode_options()
        if self.kind in ("int", "bands"):
            data.update(min=self.min, max=self.max)
        if self.unit:
            data["unit"] = self.unit
        if self.kind == "weights":
            data["fixed"] = self.fixed
        if self.kind == "indicators":
            data["indicators"] = [i.as_dict() for i in INDICATORS]
        if self.fields:
            data["fields"] = [
                {"name": n, "label": label, "min": lo, "max": hi, "unit": unit}
                for n, label, lo, hi, unit in self.fields
            ]
        return data


@dataclass(frozen=True)
class Feature:
    code: str
    label: str
    help: str = ""
    available: bool = True  # False = belum selesai dibuat: tampil "Segera", tidak bisa dinyalakan

    def as_dict(self):
        return {"code": self.code, "label": self.label, "help": self.help, "available": self.available}


def _bands(*pairs):
    return [{"label": label, "min": minimum} for label, minimum in pairs]


def _weights(*pairs):
    return [{"label": label, "weight": weight} for label, weight in pairs]


@dataclass(frozen=True)
class Indicator:
    """Indikator keaktifan guru yang bisa dihitung dari data LMS (Monitoring, Tahap 8).

    `counted` = capaian berupa jumlah (materi, tugas, ...) yang dibandingkan dengan target
    `target` per kelas-mapel per pekan; selain itu capaian = rasio yang targetnya diambil dari
    jadwal mengajar (pertemuan / hari mengajar). Cara menghitung ada di apps/monitoring/scores.py.
    """

    code: str
    label: str
    help: str
    counted: bool = False
    target: float = 1

    def as_dict(self):
        data = {"code": self.code, "label": self.label, "help": self.help, "counted": self.counted}
        if self.counted:
            data["target"] = self.target
        return data


INDICATORS = (
    Indicator("presensi", "Presensi diisi", "Pertemuan terjadwal yang presensinya sudah diisi."),
    Indicator(
        "jp", "JP terlaksana", "Jam pelajaran terjadwal yang presensinya sudah diisi (dihitung per JP)."
    ),
    Indicator(
        "nilai",
        "Penilaian diinput",
        "Penilaian langsung yang dibuat + tugas yang sudah dinilai.",
        counted=True,
        target=1,
    ),
    Indicator("materi", "Materi dibuat", "Materi pembelajaran baru.", counted=True, target=1),
    Indicator(
        "kuis",
        "Kuis & asesmen",
        "Lembar asesmen yang dibuat + sesi Kuis QR yang diselesaikan.",
        counted=True,
        target=0.5,
    ),
    Indicator("tugas", "Tugas diberikan", "Tugas baru untuk siswa.", counted=True, target=0.5),
    Indicator("aktivitas", "Hari aktif di LMS", "Hari mengajar yang ada aktivitas guru di LMS."),
)
INDICATORS_BY_CODE = {i.code: i for i in INDICATORS}
TARGET_MIN, TARGET_MAX = 0.1, 50


def _indicators(*pairs):
    rows = []
    for code, weight in pairs:
        row = {"code": code, "weight": weight}
        if INDICATORS_BY_CODE[code].counted:
            row["target"] = INDICATORS_BY_CODE[code].target
        rows.append(row)
    return rows


SETTINGS = [
    # --- Umum: gaya Beranda (halaman pertama setelah login) semua peran di sekolah ini ---
    Setting(
        "tampilan.beranda",
        "umum",
        "Tampilan Beranda",
        "choice",
        "klasik",
        options=(("klasik", "Klasik"), ("interaktif", "Interaktif")),
        help="Interaktif = pelajaran yang sedang berlangsung dengan hitung mundur, kalender 7 hari yang bisa "
        "diklik, misi & progres belajar siswa, antrean penilaian guru, dan pantauan kelas saat ini untuk admin. "
        "Berlaku untuk admin, guru, dan siswa.",
    ),
    # --- Umum: grup kelas di Ruang Obrolan (apps/chat/groups.py) ---
    Setting(
        "obrolan.grup_kelas",
        "umum",
        "Grup kelas di Ruang Obrolan",
        "bool",
        True,
        help="Setiap kelas otomatis punya satu grup. Guru yang mengajar di kelas itu dan wali kelasnya bisa "
        "mengirim; siswa hanya membaca. Dimatikan = grup disembunyikan, pesannya tidak dihapus.",
    ),
    # --- Umum: gaya tampilan semua halaman setelah login (frontend: hooks/useAppearance.js) ---
    Setting(
        "tampilan.gaya",
        "umum",
        "Gaya tampilan",
        "choice",
        DEFAULT_STYLE,
        options=STYLE_CHOICES,
        help="Ringan = menu samping putih, bar atas berwarna tema sekolah, huruf yang lebih ringan, kartu angka "
        "berwarna penuh, dan tabel lapang. Warnanya tetap mengikuti tema di Identitas Sekolah.",
    ),
    Setting(
        "tampilan.huruf",
        "umum",
        "Huruf tampilan",
        "choice",
        DEFAULT_FONT,
        options=FONT_CHOICES,
        help="Berlaku di semua halaman setelah login untuk admin, guru, dan siswa. Halaman cetak dan teks Arab "
        "di soal tidak berubah.",
    ),
    # --- Umum: periode tagihan di Status Pembayaran & syarat kartu ujian (apps/payments/periods.py) ---
    Setting(
        "pembayaran.periode",
        "umum",
        "Periode pembayaran",
        "choice",
        "triwulan",
        options=(
            ("bulanan", "Bulanan (Juli–Juni)"),
            ("triwulan", "Triwulan (4 kali setahun)"),
            ("caturwulan", "Caturwulan (3 kali setahun)"),
            ("semester", "Semester (2 kali setahun)"),
            ("tahunan", "Tahunan (sekali setahun)"),
        ),
        help="Dipakai di Status Pembayaran, impor Excel, dan syarat kartu ujian. Boleh diganti kapan saja: "
        "catatan siswa tidak berubah (mis. lunas Triwulan 2 menjadi lunas Desember).",
    ),
    # --- Umum: mode presentasi kelas (Tahap 4) ---
    Setting(
        "presentasi.ukuran_huruf",
        "umum",
        "Ukuran huruf presentasi",
        "choice",
        "besar",
        options=(("normal", "Normal"), ("besar", "Besar"), ("sangat_besar", "Sangat besar")),
        help="Ukuran huruf dasar saat materi ditampilkan di TV kelas.",
    ),
    Setting(
        "presentasi.timer_default",
        "umum",
        "Durasi timer bawaan",
        "int",
        5,
        scopes=(S, M),
        min=1,
        max=120,
        unit="menit",
        help="Durasi awal timer di mode presentasi.",
    ),
    Setting(
        "presentasi.tema",
        "umum",
        "Tema presentasi",
        "choice",
        "gelap",
        options=(("gelap", "Gelap"), ("terang", "Terang")),
        help="Gelap lebih nyaman dibaca di TV kelas; terang cocok untuk ruangan yang sangat terang.",
    ),
    Setting(
        "presentasi.tampil_timer",
        "umum",
        "Tampilkan timer",
        "bool",
        True,
        help="Timer hitung mundur di pojok layar presentasi.",
    ),
    # --- Jadwal ujian/asesmen (jam dibuka, lihat assessments/services.py::schedule_errors) ---
    Setting(
        "ujian.penerbit",
        "ujian",
        "Yang boleh menerbitkan asesmen",
        "choice",
        "guru",
        scopes=(S, C, M, K),
        options=(("guru", "Guru mapel (dan admin)"), ("panitia", "Hanya panitia/admin")),
        help="Hanya panitia/admin = guru cukup menyiapkan DRAF; asesmen diterbitkan (dan dijadikan draf lagi) "
        "oleh admin lewat menu Jadwal Ujian, sehingga siswa baru bisa melihatnya setelah panitia siap.",
    ),
    Setting(
        "ujian.wajib_jadwal",
        "ujian",
        "Asesmen wajib dijadwalkan sebelum terbit",
        "bool",
        False,
        scopes=(S, C, M, K),
        help="Menyala = asesmen tidak bisa diterbitkan sebelum jam dibuka diisi (oleh guru di form asesmen "
        "atau panitia di menu Jadwal Ujian), jadi siswa tidak bisa mengerjakan sebelum jadwalnya.",
    ),
    Setting(
        "ujian.satu_hari",
        "ujian",
        "Hanya bisa dikerjakan pada hari jadwalnya",
        "bool",
        False,
        scopes=(S, C, M, K),
        help="Menyala = tenggat harus di hari yang sama dengan jam dibuka, jadi siswa hanya bisa mengerjakan "
        "asesmen yang dijadwalkan hari itu. Tenggat remedial tidak terpengaruh.",
    ),
    Setting(
        "ujian.diujikan",
        "ujian",
        "Mapel diujikan (dihitung di rekap panitia)",
        "bool",
        True,
        scopes=(S, C, M, K),
        help="Matikan di cakupan Mapel (atau Kategori/Kelas) untuk mapel yang ujiannya tidak diadakan, mis. "
        "Bimbingan dan Konseling: mapel itu tidak dihitung di Rekap Soal Guru, Rekap Peserta Ujian, dan "
        "Kesiapan Ujian. Asesmen mapel itu tidak dihapus.",
    ),
    Setting(
        "ujian.rincian_hasil",
        "ujian",
        "Rincian hasil untuk siswa",
        "choice",
        "setelah_tenggat",
        scopes=(S, C, M, K),
        options=(
            ("setelah_tenggat", "Setelah tenggat semua kelas (siswa hanya melihat nilai total dulu)"),
            ("langsung", "Langsung setelah mengumpulkan"),
        ),
        help="Rincian = soal, jawaban siswa, dan poin per soal. Jika ditampilkan langsung, siswa yang selesai "
        "duluan tahu jawaban mana yang benar dan bisa membagikannya ke teman yang belum ujian. Tenggat dihitung "
        "dari asesmen kembar (mapel + judul + tahun ajaran sama) di semua kelas. Kunci jawaban tetap baru dibuka "
        "setelah tenggat, dan hanya jika guru mengizinkan.",
    ),
    # --- Bank Soal: analisis butir soal (panitia) ---
    Setting(
        "ujian.batas_sulit",
        "ujian",
        "Bank Soal: batas soal sulit",
        "int",
        30,
        scopes=(S, M, K),
        min=0,
        max=100,
        unit="%",
        help="Soal disebut SULIT jika rata-rata siswa mendapat poin di bawah persentase ini (tingkat kesukaran "
        "P). Soal sulit sebaiknya dibahas ulang bersama siswa.",
    ),
    Setting(
        "ujian.batas_mudah",
        "ujian",
        "Bank Soal: batas soal mudah",
        "int",
        70,
        scopes=(S, M, K),
        min=0,
        max=100,
        unit="%",
        help="Soal disebut MUDAH jika rata-rata siswa mendapat poin di atas persentase ini. Di antara batas sulit "
        "dan batas mudah = sedang.",
    ),
    Setting(
        "ujian.batas_daya_beda",
        "ujian",
        "Bank Soal: batas daya beda",
        "int",
        20,
        scopes=(S, M, K),
        min=0,
        max=100,
        help="Daya beda = selisih kesukaran 27% siswa nilai tertinggi dan 27% terendah. Di bawah batas ini soal "
        "ditandai 'perlu ditinjau' karena tidak membedakan siswa yang paham dan yang belum (mis. kunci salah "
        "atau kalimat soal membingungkan).",
    ),
    Setting(
        "ujian.batas_pengecoh",
        "ujian",
        "Bank Soal: batas pengecoh berfungsi",
        "int",
        5,
        scopes=(S, M, K),
        min=0,
        max=50,
        unit="%",
        help="Pengecoh (pilihan salah) yang dipilih kurang dari persentase siswa ini dianggap tidak berfungsi dan "
        "disarankan diganti dengan pengecoh yang lebih masuk akal.",
    ),
    Setting(
        "ujian.batas_reliabilitas",
        "ujian",
        "Bank Soal: batas reliabilitas baik",
        "int",
        70,
        scopes=(S, M, K),
        min=0,
        max=100,
        unit="%",
        help="Reliabilitas paket (Cronbach alpha / KR-20, ditulis x 100) minimal agar paket soal disebut baik. "
        "Umumnya 70 untuk ulangan kelas; ujian penentu kelulusan biasanya memakai 80.",
    ),
    # --- Kategori mapel & mode kelas (Tahap 2) ---
    Setting(
        "kelas.mode_default",
        "kategori",
        "Mode kelas bawaan",
        "mode",
        "lab",
        scopes=(S, C, M, K),
        help="Cara siswa mengakses pembelajaran. Bawaan Lab = tampilan seperti sekarang.",
    ),
    # --- Penilaian (Tahap 3 & 7) ---
    Setting(
        "nilai.skala",
        "penilaian",
        "Skala nilai",
        "choice",
        "0-100",
        options=(("0-100", "0 – 100"), ("0-4", "0 – 4"), ("predikat", "Predikat (A/B/C/D)")),
    ),
    Setting(
        "nilai.kkm",
        "penilaian",
        "KKM",
        "int",
        75,
        scopes=(S, M, K),
        min=0,
        max=100,
        help="Kriteria ketuntasan minimal (skala 100). Nilai di bawahnya ditandai merah.",
    ),
    Setting(
        "nilai.predikat",
        "penilaian",
        "Rentang predikat",
        "bands",
        _bands(("A", 90), ("B", 80), ("C", 75), ("D", 0)),
        help="Batas bawah setiap predikat (skala 100), dari yang tertinggi.",
    ),
    Setting(
        "nilai.bobot",
        "penilaian",
        "Bobot nilai rapor",
        "weights",
        _weights(("Tugas", 30), ("Kuis", 20), ("Ulangan", 50)),
        scopes=(S, C, M),
        help="Bobot setiap kelompok penilaian dalam nilai akhir. Jumlahnya harus 100%.",
    ),
    Setting(
        "nilai.pembulatan",
        "penilaian",
        "Pembulatan nilai akhir",
        "choice",
        "bulat",
        options=(
            ("bulat", "Bilangan bulat"),
            ("satu_desimal", "Satu desimal"),
            ("dua_desimal", "Dua desimal"),
        ),
    ),
    # --- Form Nilai Guru modul Rapor (RPT-C07) ---
    Setting(
        "rapor.form_bobot",
        "penilaian",
        "Form Nilai Rapor: bobot nilai akhir",
        "weights",
        _weights(("Formatif", 30), ("STS", 30), ("SAS", 40)),
        fixed=True,
        help="Dipakai Form Nilai Guru di menu Rapor. Unduh ulang form setelah mengubahnya.",
    ),
    Setting(
        "rapor.nilai_tertinggi",
        "penilaian",
        "Form Nilai Rapor: nilai tertinggi",
        "int",
        98,
        min=1,
        max=100,
        help="Nilai akhir dari form tidak akan melebihi angka ini.",
    ),
    Setting(
        "rapor.sas_terendah",
        "penilaian",
        "Form Nilai Rapor: SAS olahan terendah",
        "int",
        0,
        min=0,
        max=100,
        help="0 = SAS disalin apa adanya. Mis. 70 = SAS asli 0-100 dipetakan ke 70 sampai nilai tertinggi.",
    ),
    Setting(
        "rapor.sts_wajib",
        "penilaian",
        "Form Nilai Rapor: STS wajib diisi",
        "bool",
        True,
        help="Jika dimatikan, bobot STS yang kosong dibagi ke formatif dan SAS.",
    ),
    Setting(
        "rapor.softskill",
        "penilaian",
        "Form Nilai Rapor: aspek softskill",
        "aspects",
        [
            {
                "label": "Karakter Moral",
                "text": "religius, jujur, rendah hati, sopan santun, peduli, toleransi",
            },
            {"label": "Karakter Kerja", "text": "rajin, tekun, teliti, inovatif, bersungguh-sungguh"},
            {
                "label": "Disiplin & Tanggung Jawab",
                "text": "tepat waktu, menaati aturan, menyelesaikan tugas",
            },
            {
                "label": "Kerja Sama & Komunikasi",
                "text": "bekerja dalam tim, menghargai pendapat, santun berbicara",
            },
        ],
        help="Empat aspek (A-D) yang tertulis di Form Nilai Guru, diisi guru dengan skor 1-5. Unduh ulang form "
        "setelah mengubahnya.",
    ),
    # --- Kuis kartu QR (Tahap 5) ---
    Setting(
        "kuis_qr.jumlah_opsi",
        "kuis_qr",
        "Jumlah pilihan jawaban",
        "int",
        4,
        scopes=(S, M),
        min=2,
        max=4,
        unit="opsi",
    ),
    Setting(
        "kuis_qr.kartu_per_set", "kuis_qr", "Jumlah kartu per set", "int", 40, min=1, max=200, unit="kartu"
    ),
    Setting(
        "kuis_qr.ukuran_kartu",
        "kuis_qr",
        "Ukuran cetak kartu",
        "choice",
        "A5",
        options=(("A5", "A5"), ("A6", "A6")),
    ),
    Setting(
        "kuis_qr.tampil_hasil_layar",
        "kuis_qr",
        "Tampilkan grafik hasil di TV",
        "bool",
        True,
        scopes=(S, M),
    ),
    Setting("kuis_qr.boleh_pindai_ulang", "kuis_qr", "Jawaban boleh dipindai ulang", "bool", True),
    # --- LKPD cetak + foto (Tahap 6) ---
    Setting(
        "lkpd.ukuran_kertas",
        "lkpd",
        "Ukuran kertas LKPD",
        "choice",
        "A4",
        options=(("A4", "A4"), ("F4", "F4 / Folio"), ("A5", "A5")),
    ),
    Setting(
        "lkpd.kompresi_foto",
        "lkpd",
        "Kompresi foto LKPD",
        "fields",
        {"max_px": 1600, "quality": 70},
        fields=(("max_px", "Sisi terpanjang", 400, 4000, "px"), ("quality", "Kualitas", 30, 95, "%")),
        help="Foto diperkecil sebelum disimpan agar hemat ruang.",
    ),
    # --- Monitoring guru (Tahap 8) ---
    Setting(
        "monitoring.jabatan_akses",
        "monitoring",
        "Jabatan yang boleh membuka Monitoring",
        "multi",
        ["superadmin", "kepala_sekolah", "waka_kurikulum"],
        options=(
            ("superadmin", "Super Admin"),
            ("kepala_sekolah", "Kepala Sekolah"),
            ("waka_kurikulum", "Waka Kurikulum"),
            ("waka_kesiswaan", "Waka Kesiswaan"),
            ("lainnya", "Jabatan lainnya"),
            ("admin_sekolah", "Admin Sekolah"),
        ),
        help="Jabatan ditetapkan di daftar Akses Pimpinan di bawah. Guru biasa tidak pernah bisa membuka.",
    ),
    Setting(
        "monitoring.indikator_guru",
        "monitoring",
        "Indikator & bobot keaktifan guru",
        "indicators",
        _indicators(("presensi", 40), ("nilai", 30), ("materi", 20), ("kuis", 10)),
        help=(
            "Pilih indikator yang dihitung, bobotnya (jumlah 100%), dan target per kelas-mapel per pekan. "
            "Capaian setiap indikator maksimal 100%; skor = jumlah bobot × capaian."
        ),
    ),
    Setting(
        "monitoring.ambang_status",
        "monitoring",
        "Batas status keaktifan guru",
        "bands",
        _bands(("Aktif", 75), ("Kurang", 40), ("Belum", 0)),
        help="Skor minimal setiap status (0–100).",
    ),
    Setting(
        "monitoring.peringatan_hari",
        "monitoring",
        "Peringatan guru tanpa aktivitas",
        "int",
        7,
        min=1,
        max=90,
        unit="hari",
    ),
    Setting(
        "monitoring.periode_default",
        "monitoring",
        "Periode bawaan laporan",
        "choice",
        "minggu_ini",
        options=(("minggu_ini", "Minggu ini"), ("bulan_ini", "Bulan ini"), ("semester_ini", "Semester ini")),
    ),
    Setting(
        "monitoring.batas_jp",
        "monitoring",
        "Peringatan JP terlaksana rendah",
        "int",
        80,
        min=1,
        max=100,
        unit="%",
        help="Guru dengan JP terlaksana di bawah batas ini muncul di Peringatan.",
    ),
    Setting(
        "monitoring.batas_kehadiran",
        "monitoring",
        "Peringatan kehadiran siswa rendah",
        "int",
        75,
        min=1,
        max=100,
        unit="%",
        help="Siswa dengan kehadiran di bawah batas ini muncul di Peringatan.",
    ),
]

FEATURES = [
    Feature(
        "mode_kelas",
        "Kategori & Mode Kelas",
        "Halaman kelas guru menyesuaikan mode kelas (mis. tanpa perangkat siswa).",
    ),
    Feature("presentasi", "Mode Presentasi Kelas", "Materi dan Media Interaktif tampil penuh di TV kelas."),
    Feature(
        "penilaian_langsung", "Penilaian Langsung", "Guru memasukkan nilai tanpa pengumpulan dari siswa."
    ),
    Feature("kuis_qr", "Kuis Kartu QR", "Kuis satu kelas memakai kartu QR, dipindai HP guru."),
    Feature(
        "lkpd_foto",
        "LKPD Ber-QR & Foto Massal",
        "Bukti tugas kertas difoto dan masuk ke akun siswa.",
        available=False,
    ),
    Feature(
        "monitoring",
        "Monitoring Progres Guru",
        "Kepala Sekolah & Waka melihat keaktifan guru, kelas, dan siswa; aktivitas mulai dicatat.",
    ),
    Feature(
        "rapor", "Rapor & Buku Induk", "Buku induk siswa, nilai rapor dari asesmen LMS, dan leger semester."
    ),
]

SETTINGS_BY_KEY = {s.key: s for s in SETTINGS}
FEATURES_BY_CODE = {f.code: f for f in FEATURES}


def get_definition(key):
    try:
        return SETTINGS_BY_KEY[key]
    except KeyError:
        raise ValidationError({"key": "Pengaturan tidak dikenal."}) from None


# --- Pemeriksaan nilai per jenis isian ---


def _is_int(value):
    # bool adalah turunan int di Python; True tidak boleh dianggap angka 1.
    return isinstance(value, int) and not isinstance(value, bool)


def _check_int(setting, value):
    if not _is_int(value):
        raise ValidationError("Isi dengan bilangan bulat.")
    if not setting.min <= value <= setting.max:
        raise ValidationError(f"Isi antara {setting.min} dan {setting.max}.")
    return value


def _check_choice(setting, value):
    if value not in [v for v, _ in setting.options]:
        raise ValidationError("Pilihan tidak tersedia.")
    return value


def _check_bool(setting, value):
    if not isinstance(value, bool):
        raise ValidationError("Isi dengan ya atau tidak.")
    return value


def _check_multi(setting, value):
    allowed = [v for v, _ in setting.options]
    if not isinstance(value, list) or not value:
        raise ValidationError("Pilih minimal satu.")
    if any(item not in allowed for item in value) or len(set(value)) != len(value):
        raise ValidationError("Pilihan tidak tersedia.")
    return [v for v in allowed if v in value]  # urutan mengikuti daftar pilihan


def _clean_label(item):
    if not isinstance(item, dict) or not isinstance(item.get("label"), str):
        raise ValidationError("Setiap baris harus punya label.")
    label = item["label"].strip()
    if not label or len(label) > 30:
        raise ValidationError("Label wajib diisi (maks. 30 karakter).")
    return label


def _check_bands(setting, value):
    if not isinstance(value, list) or len(value) < 2 or len(value) > 10:
        raise ValidationError("Isi 2 sampai 10 rentang.")
    cleaned = []
    for item in value:
        label = _clean_label(item)
        minimum = item.get("min")
        if not _is_int(minimum) or not setting.min <= minimum <= setting.max:
            raise ValidationError(f"Batas bawah {label} harus bilangan bulat {setting.min}–{setting.max}.")
        cleaned.append({"label": label, "min": minimum})
    if len({b["label"].lower() for b in cleaned}) != len(cleaned):
        raise ValidationError("Label tidak boleh sama.")
    if any(a["min"] <= b["min"] for a, b in zip(cleaned, cleaned[1:])):
        raise ValidationError("Batas bawah harus urut dari yang tertinggi dan tidak boleh sama.")
    if cleaned[-1]["min"] != setting.min:
        raise ValidationError(f"Batas bawah rentang terakhir harus {setting.min}.")
    return cleaned


def _check_weights(setting, value):
    if not isinstance(value, list) or not value or len(value) > 12:
        raise ValidationError("Isi 1 sampai 12 bobot.")
    cleaned = []
    for item in value:
        label = _clean_label(item)
        weight = item.get("weight")
        if not _is_int(weight) or not 0 <= weight <= 100:
            raise ValidationError(f"Bobot {label} harus bilangan bulat 0–100.")
        cleaned.append({"label": label, "weight": weight})
    if len({w["label"].lower() for w in cleaned}) != len(cleaned):
        raise ValidationError("Label tidak boleh sama.")
    if setting.fixed and [w["label"] for w in cleaned] != [w["label"] for w in setting.default]:
        raise ValidationError("Daftar indikator tidak boleh diubah, hanya bobotnya.")
    total = sum(w["weight"] for w in cleaned)
    if total != 100:
        raise ValidationError(f"Jumlah bobot harus 100% (sekarang {total}%).")
    return cleaned


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_indicators(setting, value):
    if not isinstance(value, list) or not value or len(value) > len(INDICATORS):
        raise ValidationError(f"Pilih 1 sampai {len(INDICATORS)} indikator.")
    cleaned = []
    for item in value:
        indicator = INDICATORS_BY_CODE.get(item.get("code")) if isinstance(item, dict) else None
        if indicator is None:
            raise ValidationError("Indikator tidak dikenal.")
        weight = item.get("weight")
        if not _is_int(weight) or not 0 <= weight <= 100:
            raise ValidationError(f"Bobot {indicator.label} harus bilangan bulat 0–100.")
        row = {"code": indicator.code, "weight": weight}
        if indicator.counted:
            target = item.get("target", indicator.target)
            if not _is_number(target) or not TARGET_MIN <= target <= TARGET_MAX:
                raise ValidationError(f"Target {indicator.label} harus angka {TARGET_MIN}–{TARGET_MAX}.")
            row["target"] = round(float(target), 2)
        cleaned.append(row)
    if len({row["code"] for row in cleaned}) != len(cleaned):
        raise ValidationError("Indikator tidak boleh dipilih dua kali.")
    total = sum(row["weight"] for row in cleaned)
    if total != 100:
        raise ValidationError(f"Jumlah bobot harus 100% (sekarang {total}%).")
    return cleaned


def _check_fields(setting, value):
    if not isinstance(value, dict) or set(value) != {f[0] for f in setting.fields}:
        raise ValidationError("Isian tidak lengkap.")
    for name, label, low, high, _unit in setting.fields:
        if not _is_int(value[name]) or not low <= value[name] <= high:
            raise ValidationError(f"{label} harus bilangan bulat {low}–{high}.")
    return {name: value[name] for name, *_ in setting.fields}


def mode_options():
    """Pilihan mode kelas yang aktif (master ClassMode)."""
    return [{"value": m.code, "label": m.name} for m in ClassMode.objects.filter(is_active=True)]


def _check_mode(setting, value):
    if not isinstance(value, str) or not ClassMode.objects.filter(code=value, is_active=True).exists():
        raise ValidationError("Mode kelas tidak tersedia.")
    return value


def _check_aspects(setting, value):
    """Jumlah aspek tetap (kolom form Excel), nama wajib & berbeda, penjelasan boleh kosong."""
    total = len(setting.default)
    if not isinstance(value, list) or len(value) != total:
        raise ValidationError(f"Harus ada tepat {total} aspek.")
    result = []
    for item in value:
        label = _clean_label(item)
        text = item.get("text", "")
        if not isinstance(text, str) or len(text.strip()) > 200:
            raise ValidationError(f"Penjelasan {label} maksimal 200 karakter.")
        result.append({"label": label, "text": text.strip()})
    if len({row["label"].lower() for row in result}) != total:
        raise ValidationError("Nama aspek tidak boleh sama.")
    return result


CHECKERS = {
    "int": _check_int,
    "choice": _check_choice,
    "bool": _check_bool,
    "multi": _check_multi,
    "bands": _check_bands,
    "weights": _check_weights,
    "fields": _check_fields,
    "mode": _check_mode,
    "indicators": _check_indicators,
    "aspects": _check_aspects,
}


def clean_value(setting, value):
    """Nilai yang sudah diperiksa & dirapikan, atau ValidationError {"value": pesan}."""
    try:
        return CHECKERS[setting.kind](setting, value)
    except ValidationError as error:
        raise ValidationError({"value": error.detail}) from None
