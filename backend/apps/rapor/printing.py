"""Template cetak dokumen rapor (RPT-G02): ukuran kertas, margin, dan teks tetap.

Teks tetap (judul, label, jabatan penanda tangan) adalah DATA di `rpt_print_template.options`; nilai di bawah hanya
bawaan sistem bila sekolah belum mengubahnya (seperti paket bawaan Pengaturan Pembelajaran)."""

from .models import PrintTemplate

RAPOR_SEMESTER = "rapor_semester"
RAPOR_PKL = "rapor_pkl"
TRANSKRIP_RAPOR = "transkrip_rapor"
TRANSKRIP_NILAI = "transkrip_nilai"
SKL = "skl"
HASIL_BELAJAR = "hasil_belajar"
BUKU_INDUK = "buku_induk"
COVER_BUKU_INDUK = "cover_buku_induk"

# Penanda yang boleh dipakai di judul & narasi dokumen kelulusan (diisi saat cetak, `graduation_print.fill`).
PLACEHOLDERS = "{sekolah}, {npsn}, {tahun_ajaran}, {tanggal_lulus}"

# Nama jenjang untuk {jenjang} / {singkatan_jenjang} di Cover Buku Induk (dari jenjang sekolah, bukan diketik).
LEVEL_NAMES = {
    "sd": "SEKOLAH DASAR",
    "mi": "MADRASAH IBTIDAIYAH",
    "smp": "SEKOLAH MENENGAH PERTAMA",
    "mts": "MADRASAH TSANAWIYAH",
    "sma": "SEKOLAH MENENGAH ATAS",
    "ma": "MADRASAH ALIYAH",
    "smk": "SEKOLAH MENENGAH KEJURUAN",
}

DEFAULTS = {
    RAPOR_SEMESTER: {
        "title": "LAPORAN HASIL BELAJAR",
        "headmaster_position": "Kepala Sekolah",
        "teacher_id_label": "NIP",
        "headmaster_label": "Kepala Sekolah,",
        "homeroom_label": "Wali Kelas,",
        "parent_label": "Orangtua Murid,",
        "parent_response_label": "Tanggapan Orangtua / Wali Murid",
        "note_max_length": 500,
        "font_size": 11,
    },
    RAPOR_PKL: {
        "title": "LAPORAN PRAKTIK KERJA LAPANGAN",
        "headmaster_position": "Kepala Sekolah",
        "headmaster_label": "Kepala Sekolah,",
        "mentor_label": "Guru Pembimbing,",
        "teacher_id_label": "NIP",
        "font_size": 11,
    },
    TRANSKRIP_RAPOR: {
        "title": "TRANSKRIP NILAI RAPOR {sekolah}",
        "headmaster_position": "Kepala Sekolah",
        "headmaster_label": "Kepala Sekolah,",
        "letterhead_mode": "none",
        "letterhead_space": 40,
        "font_size": 11,
    },
    TRANSKRIP_NILAI: {
        "title": "TRANSKRIP NILAI",
        "number_format": "{urut}/TN/{bulan_romawi}/{tahun}",
        "headmaster_position": "Kepala Sekolah",
        "headmaster_label": "Kepala Sekolah,",
        "letterhead_mode": "print",
        "letterhead_space": 40,
        "font_size": 11,
    },
    HASIL_BELAJAR: {
        "title": "HASIL BELAJAR SISWA",
        "headmaster_position": "Kepala Sekolah",
        "headmaster_label": "Kepala Sekolah,",
        "letterhead_mode": "none",
        "letterhead_space": 40,
        "font_size": 11,
    },
    SKL: {
        "title": "SURAT KETERANGAN LULUS",
        "number_format": "{urut}/SKL/{bulan_romawi}/{tahun}",
        "opening": "Yang bertanda tangan di bawah ini, Kepala {sekolah}, Nomor Pokok Sekolah Nasional {npsn}, "
        "menerangkan bahwa:",
        "criteria": "Berdasarkan kriteria kelulusan yang ditetapkan satuan pendidikan dan hasil rapat dewan guru "
        "tentang kelulusan peserta didik Tahun Ajaran {tahun_ajaran}, peserta didik tersebut dinyatakan:",
        "closing": "Surat keterangan ini berlaku sementara sampai dengan diterbitkannya Ijazah.",
        "headmaster_position": "Kepala Sekolah",
        "headmaster_label": "Kepala Sekolah,",
        "letterhead_mode": "print",
        "letterhead_space": 40,
        "font_size": 11,
    },
    BUKU_INDUK: {
        "title": "BUKU INDUK SISWA {sekolah}",
        "section_student": "A. KETERANGAN SISWA",
        "section_parent": "B. KETERANGAN ORANG TUA/WALI SISWA",
        "section_progress": "C. PERKEMBANGAN SISWA",
        "photo_label": "FOTO 3X4",
        "headmaster_position": "Kepala Sekolah",
        "headmaster_label": "Kepala Sekolah,",
        "font_size": 11,
    },
    COVER_BUKU_INDUK: {
        "title": "BUKU INDUK SISWA",
        "subtitle": "{jenjang}\n( {singkatan_jenjang} )",
        "school_label": "NAMA SEKOLAH :",
        "class_label": "KELAS :",
        "ministry": "KEMENTERIAN PENDIDIKAN DASAR DAN MENENGAH\nREPUBLIK INDONESIA",
        "font_size": 12,
    },
}

# Isian teks yang boleh diubah sekolah (selain kertas & margin): {kunci: (label, panjang maks.)}.
TEXT_OPTIONS = {
    "title": ("Judul dokumen", 100),
    "headmaster_position": ("Jabatan penanda tangan (sama dengan Penanda Tangan)", 100),
    "headmaster_label": ("Label tanda tangan kepala", 100),
    "homeroom_label": ("Label tanda tangan wali kelas", 100),
    "parent_label": ("Label tanda tangan orang tua", 100),
    "parent_response_label": ("Judul kotak tanggapan orang tua", 150),
    "teacher_id_label": ("Label nomor pegawai wali kelas / pembimbing (mis. NIP / NIUP)", 20),
    "mentor_label": ("Label tanda tangan guru pembimbing", 100),
    "number_format": ("Format nomor", 100),
    "opening": ("Narasi pembuka", 1000),
    "criteria": ("Narasi kriteria kelulusan", 1000),
    "closing": ("Narasi penutup", 1000),
    "section_student": ("Judul bagian A (keterangan siswa)", 100),
    "section_parent": ("Judul bagian B (orang tua/wali)", 100),
    "section_progress": ("Judul bagian C (perkembangan siswa)", 100),
    "photo_label": ("Tulisan di kotak pas foto kosong", 30),
    "subtitle": ("Sub judul (baris baru = Enter; {jenjang}, {singkatan_jenjang})", 300),
    "school_label": ("Label nama sekolah", 50),
    "class_label": ("Label kelas", 50),
    "ministry": ("Nama kementerian (baris baru = Enter)", 300),
}
# Kop surat dokumen kelulusan: "print" = kop dicetak dari Kop Surat (Pengaturan Pembelajaran > Monitoring),
# "paper" = kertas sudah berkop (atas dikosongkan setinggi `letterhead_space` mm), "none" = tanpa kop.
LETTERHEAD_MODES = ("print", "paper", "none")
LONG_TEXT = 200  # isian lebih panjang dari ini tampil sebagai kotak teks besar
DOCUMENT_LABELS = {
    RAPOR_SEMESTER: "Rapor Semester",
    RAPOR_PKL: "Rapor PKL",
    TRANSKRIP_RAPOR: "Transkrip Rapor",
    TRANSKRIP_NILAI: "Transkrip Nilai",
    SKL: "Surat Keterangan Lulus (SKL)",
    HASIL_BELAJAR: "Hasil Belajar",
    BUKU_INDUK: "Buku Induk",
    COVER_BUKU_INDUK: "Cover Buku Induk",
}


def text_options(document_type):
    """[[kunci, label, teks panjang?]] isian teks yang dipakai jenis dokumen ini (untuk form Template Cetak)."""
    return [
        [key, label, limit > LONG_TEXT]
        for key, (label, limit) in TEXT_OPTIONS.items()
        if key in DEFAULTS[document_type]
    ]


PAPER_SIZES_MM = {"A4": (210, 297), "F4": (215, 330)}


def template_for(school, document_type=RAPOR_SEMESTER):
    """{paper_size, margins, options} dengan bawaan untuk isian yang belum diatur sekolah."""
    found = PrintTemplate.objects.filter(school=school, document_type=document_type).first()
    options = {**DEFAULTS.get(document_type, {}), **((found.options or {}) if found else {})}
    return {
        "document_type": document_type,
        "paper_size": found.paper_size if found else "A4",
        "margins": {
            "top": found.margin_top if found else 15,
            "right": found.margin_right if found else 15,
            "bottom": found.margin_bottom if found else 15,
            "left": found.margin_left if found else 20,
        },
        "options": options,
    }


def save_template(school, document_type, data):
    """Simpan kertas, margin (mm), dan teks tetap. Isian yang dikosongkan kembali ke bawaan."""
    from rest_framework.exceptions import ValidationError

    errors = {}
    paper = data.get("paper_size", "A4")
    if paper not in PAPER_SIZES_MM:
        errors["paper_size"] = "Pilih A4 atau F4."
    margins = {}
    for side in ("top", "right", "bottom", "left"):
        try:
            value = int((data.get("margins") or {}).get(side))
        except (TypeError, ValueError):
            value = -1
        if not 0 <= value <= 50:
            errors[f"margin_{side}"] = "Margin diisi 0-50 mm."
        margins[side] = value
    options = {}
    for key, (label, limit) in TEXT_OPTIONS.items():
        if key not in DEFAULTS[document_type]:
            continue
        value = str((data.get("options") or {}).get(key) or "").strip()
        if len(value) > limit:
            errors[key] = f"{label} maksimal {limit} karakter."
        if key == "number_format" and value and "{urut}" not in value:
            errors[key] = "Format nomor wajib memuat {urut}."
        if value and value != DEFAULTS[document_type].get(key):
            options[key] = value
    if "letterhead_mode" in DEFAULTS[document_type]:
        mode = (data.get("options") or {}).get("letterhead_mode") or DEFAULTS[document_type][
            "letterhead_mode"
        ]
        if mode not in LETTERHEAD_MODES:
            errors["letterhead_mode"] = "Pilih cara mencetak kop."
        elif mode != DEFAULTS[document_type]["letterhead_mode"]:
            options["letterhead_mode"] = mode
    for key, low, high in (("note_max_length", 50, 2000), ("font_size", 8, 20), ("letterhead_space", 0, 100)):
        if key not in DEFAULTS[document_type]:
            continue
        raw = (data.get("options") or {}).get(key)
        if raw in (None, ""):
            continue
        try:
            number = int(raw)
        except (TypeError, ValueError):
            number = 0
        if not low <= number <= high:
            errors[key] = f"Diisi {low}-{high}."
        elif number != DEFAULTS[document_type].get(key):
            options[key] = number
    if errors:
        raise ValidationError(errors)
    PrintTemplate.objects.update_or_create(
        school=school, document_type=document_type,
        defaults={"paper_size": paper, "margin_top": margins["top"], "margin_right": margins["right"],
                  "margin_bottom": margins["bottom"], "margin_left": margins["left"], "options": options},
    )  # fmt: skip
    return template_for(school, document_type)
