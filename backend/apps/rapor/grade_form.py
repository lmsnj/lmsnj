"""Form Nilai Guru (RPT-C07): Excel "DAFTAR NILAI ASESMEN PESERTA DIDIK" yang diunduh, diisi, lalu diunggah guru.

- Satu lembar per rombel-mapel, bentuk kolom sama dengan form sekolah (NILAI ASESMEN PAS GANJIL). Daftar siswa dari
  rombel rapor. "Nilai SAS asli" (pengerjaan pertama) dan "SAS setelah remedial" dibaca langsung dari asesmen LMS saat
  form diunduh (`grades.sas_scores`), jadi tidak bergantung pada Tarik nilai LMS; cadangannya `ReportGrade.lms_score`.
- Nilai akhir = bobot formatif / STS / SAS (Pengaturan Pembelajaran > Penilaian), dibatasi nilai tertinggi. Saat diunggah
  nilai akhir DIHITUNG ULANG di server dari isian guru; kolom N.A di file tidak dipercaya.
- Baris yang belum lengkap dilewati dan dilaporkan, tidak pernah dihitung 0 dan tidak menghapus nilai yang sudah ada.
- Mapel dengan beberapa guru (RPT-C09): nilai akhir tiap guru disimpan sendiri (`TeacherScore`), nilai rapor =
  rata-rata guru yang mengisi. Unggahan admin = nilai akhir langsung, menggantikan nilai para guru.
- Hanya nilai akhir yang disimpan; rincian formatif, STS, dan softskill tetap di file guru.
"""

import io
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction
from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from rest_framework.exceptions import ValidationError

from apps.common.excel import open_workbook
from apps.school_settings.services import SettingReader

from . import access, grades, locks
from .models import ClassGroup, GradeSource, ReportGrade, TeacherScore

MARK = "FORM-NILAI-RAPOR"
FIRST_ROW = 8
FORMATIVE = range(3, 11)  # kolom C-J
AVERAGE, STS, SAS, FINAL = 11, 12, 13, 14  # K, L, M, N
SOFTSKILL = range(15, 19)  # O-R
# Aspek A-D dan skala mengikuti "Ketentuan Pengisian Nilai Asesmen Peserta Didik" dari Waka Kurikulum (RPT-C11).
SOFTSKILL_ASPECTS = [
    ("Karakter Moral", "religius, rendah hati, sopan santun, hormat, peduli, toleransi"),
    (
        "Karakter Kerja",
        "rajin, tekun, teliti, inovatif, bersungguh-sungguh, memiliki kualitas kerja atau berjiwa wirausaha",
    ),
    (
        "Trilogi Santri",
        "memperhatikan kewajiban fardhu 'ain, mawas diri dengan meninggalkan dosa-dosa besar, "
        "berbudi luhur kepada Allah dan sesama",
    ),
    (
        "Panca Kesadaran Santri",
        "kesadaran beragama, berilmu, bermasyarakat, berbangsa dan bernegara, serta berorganisasi",
    ),
]
SOFTSKILL_LEVELS = [  # skor 1-5
    ("Sangat Kurang", "sering menunjukkan perilaku negatif, perlu pendampingan intensif"),
    ("Kurang", "kurang tanggung jawab, sering perlu diingatkan"),
    ("Cukup", "perlu diarahkan, tapi masih bisa mengikuti nilai-nilai dasar"),
    ("Baik", "umumnya baik, sesekali perlu pengingat ringan"),
    ("Sangat Baik", "selalu menunjukkan perilaku positif, konsisten, menjadi teladan"),
]
SOFTSKILL_SCALE = ", ".join(f"{score} = {SOFTSKILL_LEVELS[score - 1][0]}" for score in range(5, 0, -1))
SOFTSKILL_AVERAGE, SAS_ORIGINAL, STUDENT_ID = 19, 20, 21  # S, T, U (tersembunyi)
# V: sengaja di belakang kolom tersembunyi agar form yang sudah diunduh guru sebelum kolom ini ada tetap bisa diunggah.
SAS_REMEDIAL = 22
INCOMPLETE = "Belum lengkap"

_side = Side(style="thin", color="94A3B8")
BORDER = Border(left=_side, right=_side, top=_side, bottom=_side)
HEADER = PatternFill("solid", fgColor="1F8A4C")
INPUT = PatternFill("solid", fgColor="FFFBEB")
COMPUTED = PatternFill("solid", fgColor="F1F5F9")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)


def rules_for(school):
    """Aturan pengolahan nilai sekolah ini."""
    reader = SettingReader(school)
    weights = [item["weight"] for item in reader.get("rapor.form_bobot")]
    top = reader.get("rapor.nilai_tertinggi")
    return {
        "formative": weights[0],
        "sts": weights[1],
        "sas": weights[2],
        "max_score": top,
        "sas_min": min(reader.get("rapor.sas_terendah"), top),
        # bobot STS 100% = tidak ada komponen lain yang bisa menggantikannya
        "sts_required": reader.get("rapor.sts_wajib") or weights[1] == 100,
    }


# --- Hitungan (fungsi murni) ---


def half_up(value):
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def processed_sas(original, rules):
    """SAS asli -> SAS olahan. Batas bawah 0 = disalin apa adanya; selain itu 0-100 dipetakan lurus ke
    [batas bawah, nilai tertinggi], jadi urutan siswa tidak berubah. Hasil tidak pernah melewati nilai tertinggi.
    """
    if original is None:
        return None
    top, low = Decimal(rules["max_score"]), Decimal(rules["sas_min"])
    if low <= 0:
        return min(original, top)
    return Decimal(half_up(low + original * (top - low) / 100))


def final_score(formative, sts, sas, rules):
    """(nilai akhir, [yang belum diisi]). `formative` = daftar nilai yang terisi."""
    missing = []
    if not formative:
        missing.append("formatif")
    if sts is None and rules["sts_required"]:
        missing.append("STS")
    if sas is None:
        missing.append("SAS")
    if missing:
        return None, missing
    parts = [(rules["formative"], sum(formative) / len(formative)), (rules["sas"], sas)]
    if sts is not None:
        parts.append((rules["sts"], sts))
    total = sum(weight for weight, _ in parts)
    value = sum(Decimal(weight) * score for weight, score in parts) / total
    return min(half_up(value), rules["max_score"]), []


def parse_number(value):
    """Isi sel -> Decimal 0-100, None jika kosong, ValueError jika salah. Koma desimal diterima."""
    text = "" if value is None else str(value).strip().replace(",", ".")
    if not text or text == "-":
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"“{value}” bukan angka") from None
    if not number.is_finite() or not 0 <= number <= 100:
        raise ValueError(f"“{value}” harus 0-100")
    return number


# --- Rombel & mapel milik pengguna ---


def editable_sheets(user, school, term):
    """[(rombel, mapel kurikulum)] yang nilainya boleh diubah pengguna di semester ini, urut mapel lalu rombel."""
    operator = access.is_operator(user)
    result = []
    groups = ClassGroup.objects.filter(school=school, academic_year=term.academic_year).select_related(
        "program", "school"
    )
    teachers = access.class_teachers([g.classroom_id for g in groups])
    for group in groups:
        for curriculum in grades.curricula_for(group, term):
            if operator or user in access.owners_of(group, curriculum, teachers):
                result.append((group, curriculum))
    return sorted(result, key=lambda x: (x[1].subject.name, len(x[0].grade), x[0].grade, x[0].name, x[1].id))


def overview(user, school, term):
    """Daftar mapel untuk dipilih + kemajuan pengisian per mapel."""
    pairs = editable_sheets(user, school, term)
    states = locks.state_map(school=school, term=term)
    filled = {}
    for group_id, curriculum_id, source, score in ReportGrade.objects.filter(
        school=school, term=term, score__isnull=False
    ).values_list("class_group_id", "curriculum_id", "source", "score"):
        counts = filled.setdefault((group_id, curriculum_id), [0, 0])
        counts[0] += 1
        counts[1] += source == GradeSource.FORM
    own = None  # guru melihat jumlah isiannya sendiri, bukan isian guru lain di mapel yang sama
    if not access.is_operator(user):
        rows = TeacherScore.objects.filter(school=school, teacher=user, grade__term=term)
        own = Counter(rows.values_list("grade__class_group_id", "grade__curriculum_id"))
    sizes, subjects = {}, {}
    for group, curriculum in pairs:
        if group.id not in sizes:
            sizes[group.id] = len(grades.members_of(group, term))
        item = subjects.setdefault(
            curriculum.subject_id,
            {"id": curriculum.subject_id, "name": curriculum.subject.name, "students": 0, "graded": 0,
             "from_form": 0, "class_groups": []},
        )  # fmt: skip
        graded, from_form = filled.get((group.id, curriculum.id), (0, 0))
        if own is not None:
            from_form = own[(group.id, curriculum.id)]
        item["students"] += sizes[group.id]
        item["graded"] += graded
        item["from_form"] += from_form
        item["class_groups"].append(
            {
                "id": group.id,
                "name": group.name,
                "locked": states.get((group.id, term.id), "draft") != "draft",
            }
        )
    return list(subjects.values())


# --- Unduh ---


def _number(value):
    """Decimal/int untuk rumus Excel tanpa ekor desimal."""
    return format(Decimal(value).normalize(), "f")


def _formulas(row, rules):
    top, low = rules["max_score"], rules["sas_min"]
    sas = f"MAX(T{row},V{row})"  # sel kosong diabaikan MAX
    weights = {k: _number(Decimal(rules[k]) / 100) for k in ("formative", "sts", "sas")}
    if low <= 0:
        processed = f'=IF(COUNT(T{row},V{row})=0,"",MIN({top},{sas}))'
    else:
        processed = f'=IF(COUNT(T{row},V{row})=0,"",ROUND({low}+{sas}*{top - low}/100,0))'
    full = f"({weights['formative']}*K{row}+{weights['sts']}*L{row}+{weights['sas']}*M{row})"
    if rules["sts_required"]:
        needed, value = f'COUNT(C{row}:J{row})=0,L{row}="",M{row}=""', full
    else:
        without = (
            f"(({weights['formative']}*K{row}+{weights['sas']}*M{row})"
            f"/({weights['formative']}+{weights['sas']}))"
        )
        needed, value = f'COUNT(C{row}:J{row})=0,M{row}=""', f'IF(L{row}="",{without},{full})'
    soft = f"AVERAGE(O{row}:R{row})"
    levels = ",".join(f'"{name}"' for name, _ in SOFTSKILL_LEVELS)
    return {
        AVERAGE: f'=IF(COUNT(C{row}:J{row})=0,"",AVERAGE(C{row}:J{row}))',
        SAS: processed,
        FINAL: (
            f'=IF(AND(COUNT(C{row}:J{row})=0,L{row}=""),"",'
            f'IF(OR({needed}),"{INCOMPLETE}",MIN({top},ROUND({value},0))))'
        ),
        # mis. "4 (Baik)"; kategori = rerata dibulatkan. Kolom ini tidak dibaca saat unggah.
        SOFTSKILL_AVERAGE: (
            f'=IF(COUNT(O{row}:R{row})=0,"",ROUND({soft},2)&" ("&CHOOSE(ROUND({soft},0),{levels})&")")'
        ),
    }


def _guide(sheet, rules):
    sheet.title = "Petunjuk"
    sheet.column_dimensions["A"].width = 110
    if rules["sas_min"] > 0:
        sas = (
            f"Kolom SAS terisi otomatis dari SAS asli (0-100 menjadi {rules['sas_min']}-{rules['max_score']}). "
            "Boleh Anda ganti dengan angka lain."
        )
    else:
        sas = (
            f"Kolom SAS terisi otomatis dari SAS asli (paling tinggi {rules['max_score']}). "
            "Boleh Anda ganti dengan nilai SAS yang sudah diolah."
        )
    sts = (
        "STS wajib diisi."
        if rules["sts_required"]
        else "Jika STS tidak ada, kosongkan: bobotnya dibagi ke formatif dan SAS."
    )
    lines = [
        "PETUNJUK PENGISIAN FORM NILAI RAPOR",
        "1. Isi kotak kuning saja: Formatif 1-8 (minimal satu), STS, dan Softskill. Nilai 0-100, Softskill 1-5.",
        "2. Nilai SAS asli (kolom T) = nilai ujian pertama di LMS, sebelum remedial. Jika kosong (ujian di luar LMS atau "
        "siswa belum ujian), ketik nilainya di kolom itu. Siswa yang remedial: hasilnya ada di kolom V dan itu yang dipakai.",
        f"3. {sas}",
        f"4. {sts}",
        f"5. N.A dihitung otomatis: {rules['formative']}% formatif + {rules['sts']}% STS + {rules['sas']}% SAS, "
        f"paling tinggi {rules['max_score']}.",
        f"6. Tulisan “{INCOMPLETE}” berarti masih ada nilai yang kosong; siswa itu belum masuk rapor saat diunggah.",
        "7. Jangan mengubah urutan, nama siswa, atau nama lembar. Setiap lembar = satu kelas dan satu mapel.",
        "8. Simpan file ini (format .xlsx), lalu unggah di LMS: menu Rapor > Nilai > Form Nilai Guru.",
        "9. Jika kolom SAS atau N.A tampak kosong, klik “Enable Editing / Aktifkan Pengeditan” di bagian atas Excel.",
        "10. Boleh diunggah berkali-kali. Simpan file Anda, karena LMS hanya menyimpan nilai akhirnya.",
        "11. Mapel diampu 2 guru atau lebih: SEMUA guru boleh mengisi, masing-masing di formnya sendiri. "
        "Jika semua mengisi, nilai rapor = rata-rata N.A mereka; jika hanya satu yang mengisi, nilainya yang dipakai.",
        "12. Formatif Hardskill 1-8 = nilai pengetahuan/keterampilan dari tugas, praktik, atau ulangan harian. Kolom 1 = "
        "penilaian ke-1, dan seterusnya. Isi sebanyak penilaian yang ada; kolom yang kosong tidak dihitung 0.",
        "13. Softskill = sikap, kebiasaan, karakter santri, dan nilai kepesantrenan. Diisi ANGKA 1-5 (bukan huruf):",
        *(f"      {letter} = {name}: {text}." for letter, (name, text) in zip("ABCD", SOFTSKILL_ASPECTS)),
        "14. Arti angka softskill (rerata A-D dan kategorinya terisi otomatis):",
        *(
            f"      {score} = {name}: {text}."
            for score, (name, text) in reversed(list(enumerate(SOFTSKILL_LEVELS, start=1)))
        ),
        "15. Softskill boleh dikosongkan: tidak dihitung dalam N.A dan tidak disimpan di LMS (hanya di file Anda).",
    ]
    for index, line in enumerate(lines, start=1):
        cell = sheet.cell(index if index == 1 else index + 1, 1, line)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        cell.font = Font(bold=index == 1, size=14 if index == 1 else 11)


def _title(group, curriculum, used):
    code = curriculum.leger_code or curriculum.subject.code
    base = "".join(c for c in f"{group.name} {code}" if c not in r"[]:*?/\'")[:31]
    title, number = base, 2
    while title.lower() in used:
        title = f"{base[:27]} ({number})"
        number += 1
    used.add(title.lower())
    return title


def _head(sheet, group, curriculum, term, teacher):
    sheet["A1"] = "DAFTAR NILAI ASESMEN PESERTA DIDIK"
    sheet["A2"] = f"SEMESTER {term.get_semester_display().upper()} TAHUN AJARAN {term.academic_year}"
    for row in (1, 2):
        sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=SAS_ORIGINAL)
        sheet.cell(row, 1).font = Font(bold=True, size=13)
        sheet.cell(row, 1).alignment = CENTER
    sheet["A4"] = f"KELAS : {group.name}"
    sheet["L4"] = f"MATA PELAJARAN : {curriculum.subject.name}"
    sheet["A5"] = f"GURU : {teacher}" if teacher else None
    for name in ("A4", "L4", "A5"):
        sheet[name].font = Font(bold=True)
    merged = [
        ("A6:A7", "NO."), ("B6:B7", "NAMA SISWA"), ("C6:K6", "FORMATIF HARDSKILL (0-100)"), ("L6:M6", "SUMATIF"),
        ("N6:N7", "N.A"), ("O6:S6", "SOFTSKILL (1-5)"), ("T6:T7", "NILAI SAS ASLI"),
    ]  # fmt: skip
    for area, text in merged:
        sheet[area.split(":")[0]] = text
    for column, text in enumerate([*range(1, 9), "RERATA", "STS", "SAS"], start=3):
        sheet.cell(7, column, text)
    for column, text in enumerate(
        [*(f"{letter}\n{name}" for letter, (name, _) in zip("ABCD", SOFTSKILL_ASPECTS)), "RERATA"], start=15
    ):
        sheet.cell(7, column, text)
    for row in (6, 7):
        for column in range(1, SAS_ORIGINAL + 1):
            cell = sheet.cell(row, column)
            cell.fill, cell.border, cell.alignment = HEADER, BORDER, CENTER
            cell.font = Font(bold=True, color="FFFFFF", size=10)
    sheet.row_dimensions[7].height = 42  # nama aspek softskill sampai tiga baris
    sheet["V6"] = "SAS SETELAH REMEDIAL"
    for name in ("V6", "V7"):
        cell = sheet[name]
        cell.fill, cell.border, cell.alignment = HEADER, BORDER, CENTER
        cell.font = Font(bold=True, color="FFFFFF", size=10)
    for area in [*(area for area, _ in merged), "V6:V7"]:
        sheet.merge_cells(area)


def _sas_note(sheet, found, total):
    if found:
        text = f"NILAI SAS ASLI DARI LMS : {found} dari {total} siswa"
        if found < total:
            text += " (yang kosong: ketik di kolom T)"
    else:
        text = "NILAI SAS ASLI : tidak ditemukan di LMS untuk kelas dan mapel ini. Ketik nilainya di kolom T."
    sheet["L5"] = text
    sheet["L5"].font = Font(bold=True, color="1F8A4C" if found == total else "B91C1C")


def _fill_sheet(sheet, group, curriculum, term, rules):
    owners = access.owners_of(group, curriculum, access.class_teachers([group.classroom_id]))
    teacher = " / ".join(owner.full_name for owner in owners)
    _head(sheet, group, curriculum, term, teacher)
    if len(owners) > 1:
        sheet["A3"] = (
            f"Mapel ini diampu {len(owners)} guru: SEMUA boleh mengisi, masing-masing di formnya sendiri. "
            "Nilai rapor = rata-rata guru yang mengisi."
        )
        sheet["A3"].font = Font(bold=True, color="B45309")
    sheet.cell(1, STUDENT_ID, f"{MARK}|{group.id}|{curriculum.id}|{term.id}")
    members = grades.members_of(group, term)
    pulled = dict(
        ReportGrade.objects.filter(term=term, curriculum=curriculum).values_list("student_id", "lms_score")
    )
    live = grades.sas_scores(group, term, curriculum)
    scores = {m.student_id: live.get(m.student.user_id) or (pulled.get(m.student_id), None) for m in members}
    _sas_note(sheet, sum(original is not None for original, _ in scores.values()), len(members))
    last = FIRST_ROW + len(members) - 1
    inputs = {*FORMATIVE, STS, *SOFTSKILL}
    for index, member in enumerate(members):
        row = FIRST_ROW + index
        original, after_remedial = scores[member.student_id]
        values = {1: index + 1, 2: member.student.full_name, SAS_ORIGINAL: original,
                  STUDENT_ID: member.student_id, **_formulas(row, rules)}  # fmt: skip
        for column in range(1, SAS_ORIGINAL + 1):
            cell = sheet.cell(row, column, values.get(column))
            cell.border = BORDER
            cell.alignment = Alignment(horizontal="left" if column == 2 else "center", vertical="center")
            editable = column in inputs or (column == SAS_ORIGINAL and original is None)
            if editable or column == SAS:
                cell.protection = Protection(locked=False)
            cell.fill = INPUT if editable else COMPUTED if column not in (1, 2) else PatternFill()
            if column == AVERAGE:
                cell.number_format = "0.0"
            if column == FINAL:
                cell.font = Font(bold=True)
        sheet.cell(row, STUDENT_ID, member.student_id)
        remedial = sheet.cell(row, SAS_REMEDIAL, after_remedial)
        remedial.border, remedial.alignment, remedial.fill = BORDER, CENTER, COMPUTED
    if members:
        score = DataValidation(
            type="decimal", operator="between", formula1="0", formula2="100", allow_blank=True
        )
        score.error, score.errorTitle = "Isi nilai 0 sampai 100.", "Nilai tidak sesuai"
        soft = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True)
        soft.promptTitle, soft.prompt = "Softskill 1-5 (boleh kosong)", SOFTSKILL_SCALE
        soft.showInputMessage = True
        soft.error, soft.errorTitle = "Isi softskill 1 sampai 5.", "Nilai tidak sesuai"
        score.add(f"C{FIRST_ROW}:J{last}")
        score.add(f"L{FIRST_ROW}:M{last}")
        score.add(f"T{FIRST_ROW}:T{last}")
        soft.add(f"O{FIRST_ROW}:R{last}")
        sheet.add_data_validation(score)
        sheet.add_data_validation(soft)
        sheet.conditional_formatting.add(
            f"N{FIRST_ROW}:N{last}",
            FormulaRule(
                formula=[f'N{FIRST_ROW}="{INCOMPLETE}"'],
                font=Font(color="B91C1C", bold=True),
                fill=PatternFill("solid", bgColor="FEE2E2"),
            ),
        )
    widths = {1: 5, 2: 38, AVERAGE: 9, FINAL: 14, SOFTSKILL_AVERAGE: 20, SAS_ORIGINAL: 11}
    widths.update(dict.fromkeys(SOFTSKILL, 12))
    for column in range(1, SAS_ORIGINAL + 1):
        sheet.column_dimensions[get_column_letter(column)].width = widths.get(column, 6)
    sheet.column_dimensions[get_column_letter(STUDENT_ID)].hidden = True
    sheet.column_dimensions[get_column_letter(SAS_REMEDIAL)].width = 12
    sheet.freeze_panes = f"C{FIRST_ROW}"
    # Tanpa kata sandi: hanya mencegah rumus & nama terhapus tidak sengaja.
    sheet.protection.sheet = True
    sheet.protection.formatColumns = False
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True


def build(user, school, term, subject_id=None):
    """Isi file Excel (bytes) + nama file. `subject_id` kosong = semua mapel pengguna."""
    states = locks.state_map(school=school, term=term)
    pairs = [
        (g, c)
        for g, c in editable_sheets(user, school, term)
        if (subject_id is None or c.subject_id == subject_id)
        and states.get((g.id, term.id), "draft") == "draft"
    ]
    if not pairs:
        raise ValidationError({"subject": "Tidak ada kelas yang nilainya bisa Anda isi untuk mapel ini."})
    rules = rules_for(school)
    workbook = Workbook()
    _guide(workbook.active, rules)
    used = {"petunjuk"}
    for group, curriculum in pairs:
        _fill_sheet(workbook.create_sheet(_title(group, curriculum, used)), group, curriculum, term, rules)
    workbook.active = 1
    workbook["Petunjuk"].sheet_view.tabSelected = False
    buffer = io.BytesIO()
    workbook.save(buffer)
    subjects = {c.subject.code for _, c in pairs}
    label = subjects.pop() if len(subjects) == 1 else "semua-mapel"
    safe = "".join(c if c.isalnum() or c == "-" else "_" for c in label)
    return buffer.getvalue(), f"form-nilai-{safe}.xlsx"


# --- Unggah ---


def _existing(group, curriculum, term, user):
    """{siswa: (nilai form guru lain, nilai yang diketik orang lain di tabel atau None)} sebelum disimpan."""
    result = {}
    for grade in (
        ReportGrade.objects.filter(term=term, curriculum=curriculum)
        .select_related("updated_by")
        .prefetch_related("teacher_scores__teacher")
    ):
        others = [
            {"teacher": t.teacher.full_name, "score": t.score}
            for t in grade.teacher_scores.all()
            if t.teacher_id != user.id
        ]
        typed = None
        if grade.source == GradeSource.MANUAL and grade.score is not None and grade.updated_by_id != user.id:
            typed = {"by": grade.updated_by.full_name if grade.updated_by else "", "score": grade.score}
        result[grade.student_id] = (others, typed)
    return result


def _parse_mark(value):
    parts = str(value or "").split("|")
    if len(parts) != 4 or parts[0] != MARK or not all(p.isdigit() for p in parts[1:]):
        return None
    return tuple(int(p) for p in parts[1:])


def _read_row(values, rules):
    """(sudah disentuh guru?, nilai akhir, [yang kurang]); ValueError jika ada isian salah."""

    def number(column, label):
        try:
            return parse_number(values[column - 1])
        except ValueError as error:
            raise ValueError(f"{label} {error}") from None

    formative = [number(c, f"Formatif {c - 2}") for c in FORMATIVE]
    formative = [v for v in formative if v is not None]
    sts = number(STS, "STS")
    original = number(SAS_ORIGINAL, "Nilai SAS asli")
    sas = number(SAS, "SAS")
    if sas is None:  # rumus belum pernah dihitung aplikasi Excel
        remedial = number(SAS_REMEDIAL, "SAS setelah remedial")
        sas = processed_sas(max((v for v in (original, remedial) if v is not None), default=None), rules)
    if not formative and sts is None:
        return False, None, []
    score, missing = final_score(formative, sts, sas, rules)
    return True, score, missing


def run_import(user, school, term, file, dry_run):
    """Periksa / simpan semua lembar. Satu isian salah = tidak ada yang disimpan; baris belum lengkap dilewati."""
    allowed = {(g.id, c.id): (g, c) for g, c in editable_sheets(user, school, term)}
    averaged = not access.is_operator(user)
    rules = rules_for(school)
    workbook = open_workbook(file)
    errors, report, saves, seen = [], [], [], set()
    for sheet in workbook.worksheets:
        rows = list(sheet.iter_rows(min_row=1, max_row=300, max_col=SAS_REMEDIAL, values_only=True))
        mark = _parse_mark(rows[0][STUDENT_ID - 1] if rows and len(rows[0]) >= STUDENT_ID else None)
        if mark is None:
            continue  # Petunjuk atau lembar tambahan guru
        group_id, curriculum_id, term_id = mark
        if term_id != term.id:
            errors.append(f"{sheet.title}: form ini untuk semester lain. Unduh form semester {term}.")
            continue
        if (group_id, curriculum_id) not in allowed:
            errors.append(f"{sheet.title}: Anda tidak dapat mengisi nilai kelas dan mapel ini.")
            continue
        if mark in seen:
            errors.append(f"{sheet.title}: kelas dan mapel ini ada di dua lembar. Hapus salah satunya.")
            continue
        seen.add(mark)
        group, curriculum = allowed[(group_id, curriculum_id)]
        item = {"sheet": sheet.title, "class_group": group.name, "subject": curriculum.subject.name,
                "ready": 0, "empty": 0, "incomplete": [], "locked": False, "scores": []}  # fmt: skip
        report.append(item)
        if not locks.is_editable(group, term):
            item["locked"] = True
            continue
        members = {m.student_id: m.student for m in grades.members_of(group, term)}
        existing = _existing(group, curriculum, term, user)
        found, records = set(), []
        for number, values in enumerate(rows[FIRST_ROW - 1 :], start=FIRST_ROW):
            values = [*values, *[None] * (SAS_REMEDIAL - len(values))]
            student_id, name = values[STUDENT_ID - 1], str(values[1] or "").strip()
            if student_id is None and not name:
                continue
            student = members.get(student_id)
            if student is None or student_id in found:
                errors.append(
                    f"{sheet.title} baris {number}: {name or 'siswa'} tidak dikenali. Unduh form terbaru."
                )
                continue
            if name.casefold() != student.full_name.strip().casefold():
                errors.append(
                    f"{sheet.title} baris {number}: nama “{name}” seharusnya {student.full_name}. "
                    "Jangan mengubah atau mengurutkan nama siswa."
                )
                continue
            found.add(student_id)
            try:
                touched, score, missing = _read_row(values, rules)
            except ValueError as error:
                errors.append(f"{sheet.title} baris {number} ({name}): {error}.")
                continue
            if not touched:
                item["empty"] += 1
            elif missing:
                item["incomplete"].append(f"{name} ({', '.join(missing)})")
            else:
                item["ready"] += 1
                others, typed = existing.get(student_id, ([], None))
                combined = (
                    grades.combined_score([score, *(o["score"] for o in others)]) if averaged else score
                )
                item["scores"].append(
                    {"name": name, "score": combined, "own": score, "others": others, "typed": typed}
                )
                records.append(
                    {"student": student_id, "curriculum": curriculum.id, "score": score,
                     "source": GradeSource.FORM}
                )  # fmt: skip
        item["empty"] += len(members) - len(found)  # siswa baru yang belum ada di file
        saves.append((group, curriculum, records))
    workbook.close()
    if not errors and not report:
        errors.append("File ini bukan Form Nilai Guru dari LMS. Unduh formnya dulu, lalu isi file itu.")
    if errors:
        raise ValidationError({"records": errors[:30]})
    if not dry_run:
        with transaction.atomic():
            for group, curriculum, records in saves:
                if records:
                    grades.save_records(group, term, {curriculum.id: curriculum}, records, user)
    return {
        "dry_run": dry_run,
        "averaged": averaged,
        "ready": sum(i["ready"] for i in report),
        "sheets": report,
    }
