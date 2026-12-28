"""Aturan bisnis modul Rapor yang dipakai beberapa view (pengaturan, nilai, leger)."""

from django.db import transaction
from django.db.models import Q
from rest_framework.exceptions import ValidationError

from apps.academics.models import TeachingAssignment

from . import locks
from .models import (
    AcademicTerm,
    ClassGroup,
    Curriculum,
    DescriptionBank,
    Predicate,
    ReportArchive,
    ReportState,
    Signatory,
    SubjectGroup,
)

# Paket awal yang bisa dibuat sekali klik (tombol "Buat isian awal"); setelah itu sepenuhnya data
# sekolah dan boleh diubah/dihapus. Nilai mengikuti PRD (bawaan Kurikulum Merdeka).
STARTER_PREDICATES = [("Sangat Baik", 80, 100), ("Baik", 50, 79), ("Perlu Bimbingan", 0, 49)]
STARTER_SUBJECT_GROUPS = [
    "Mata Pelajaran Umum",
    "Mata Pelajaran Kejuruan",
    "Mata Pelajaran Pilihan",
    "Muatan Lokal",
]


# --- Tahun ajaran & semester ---


@transaction.atomic
def activate_term(term):
    """Hanya satu semester aktif per sekolah."""
    AcademicTerm.objects.filter(school=term.school, is_active=True).exclude(pk=term.pk).update(
        is_active=False
    )
    if not term.is_active:
        term.is_active = True
        term.save(update_fields=["is_active"])
    return term


def active_term(school):
    return AcademicTerm.objects.filter(school=school, is_active=True).first()


def default_year(school):
    """Tahun ajaran bawaan struktur kurikulum & bank deskripsi: semester aktif, cadangannya semester terbaru."""
    term = active_term(school) or (
        AcademicTerm.objects.filter(school=school).order_by("-academic_year", "-semester").first()
    )
    return term.academic_year if term else ""


def grade_index(school, grade):
    """Posisi tingkat di jenjang sekolah (SMK: X = 0, XI = 1, XII = 2)."""
    grades = list(school.grades)
    if grade not in grades:
        raise ValidationError({"grade": "Tingkat tidak dikenal di jenjang sekolah ini."})
    return grades.index(grade)


def semester_number(class_group, term):
    """Semester ke-n rombel pada semester itu: dihitung dari tingkat, tidak pernah diketik.
    Contoh: XI Genap = 2 x 1 + 2 = semester 4."""
    return grade_index(class_group.school, class_group.grade) * 2 + term.semester


def semester_number_from_entry(entry_year, term):
    """Semester ke-n dari tahun masuk angkatan (dipakai label transkrip): 2024/2025 Ganjil angkatan 2024 = 1."""
    return (term.start_year - entry_year) * 2 + term.semester


# --- Penanda tangan ---


def archive_of(class_group, term):
    """Arsip rapor lama (tanggal & wali kelas saat itu), None untuk rapor yang dibuat di LMS."""
    return ReportArchive.objects.filter(class_group=class_group, term=term).first()


def term_report_date(term):
    """Tanggal rapor semester. Belum diisi admin = tanggal semester yang sama dari tahun ajaran terakhir yang punya
    tanggal, digeser ke tahun ini (19-12-2025 -> 19-12-2026). None jika belum pernah ada."""
    if term.report_date:
        return term.report_date
    previous = (
        AcademicTerm.objects.filter(
            school=term.school_id,
            semester=term.semester,
            academic_year__lt=term.academic_year,
            report_date__isnull=False,
        )
        .order_by("-academic_year")
        .first()
    )
    if previous is None:
        return None
    day = previous.report_date
    year = day.year + term.start_year - previous.start_year
    try:
        return day.replace(year=year)
    except ValueError:  # 29 Februari
        return day.replace(year=year, day=28)


def report_date_of(class_group, term):
    archive = archive_of(class_group, term)
    return (archive.report_date if archive else None) or term_report_date(term)


def signatory_on(school, position, date):
    """Pejabat yang menjabat pada tanggal dokumen. Urutan: Penanda Tangan berperiode di modul Rapor (untuk riwayat
    pejabat lama), lalu pimpinan aktif di LMS (Monitoring > Pimpinan) dengan jabatan bernama sama, jadi data Kepala
    Sekolah tidak perlu diketik ulang. None jika keduanya tidak ada."""
    found = None
    if (
        date is not None
    ):  # tanpa tanggal dokumen (mis. tanggal rapor belum diisi) masa jabatan tidak bisa dicek
        found = (
            Signatory.objects.filter(school=school, position__iexact=position, starts_on__lte=date)
            .filter(Q(ends_on__isnull=True) | Q(ends_on__gte=date))
            .order_by("-starts_on")
            .first()
        )
    return found or lms_signatory(school, position)


def lms_signatory(school, position):
    """Pimpinan aktif LMS sebagai Signatory (tidak disimpan, `from_lms` = True): nama & NIP dari akun gurunya, label
    nomor = label nomor pegawai di Template Cetak rapor semester (mis. NIP / NIUP)."""
    from apps.monitoring.models import LeadershipAccess, Position

    from . import printing

    position = (position or "").strip()
    codes = [code for code, label in Position.choices if label.lower() == position.lower()]
    if not codes:
        return None
    leader = (
        LeadershipAccess.objects.filter(
            school=school, position__in=codes, is_active=True, user__is_active=True
        )
        .select_related("user")
        .order_by("-created_at")
        .first()
    )
    if leader is None:
        return None
    label = printing.template_for(school)["options"].get("teacher_id_label", "")
    signatory = Signatory(
        school=school,
        position=position,
        name=leader.user.full_name,
        id_label=label if leader.user.nip else "",
        id_number=leader.user.nip or "",
        starts_on=leader.created_at.date(),
    )
    signatory.from_lms = True
    return signatory


def check_signatory_period(school, position, starts_on, ends_on, exclude_id=None):
    """Masa jabatan satu jabatan tidak boleh tumpang tindih, agar dokumen sejenis tidak memuat
    dua pejabat (dua NIUP) berbeda pada tanggal yang sama."""
    if ends_on and ends_on < starts_on:
        raise ValidationError({"ends_on": "Tanggal selesai tidak boleh sebelum tanggal mulai."})
    others = Signatory.objects.filter(school=school, position__iexact=position).exclude(pk=exclude_id)
    for other in others:
        other_end = other.ends_on
        overlap = (ends_on is None or other.starts_on <= ends_on) and (
            other_end is None or starts_on <= other_end
        )
        if overlap:
            raise ValidationError(
                {"starts_on": f"Masa jabatan bertumpuk dengan {other.name} ({other.starts_on:%d-%m-%Y})."}
            )


# --- Predikat ---


def check_predicate_range(school, min_score, max_score, exclude_id=None):
    if min_score > max_score:
        raise ValidationError({"min_score": "Nilai minimal tidak boleh lebih besar dari nilai maksimal."})
    clash = (
        Predicate.objects.filter(school=school, min_score__lte=max_score, max_score__gte=min_score)
        .exclude(pk=exclude_id)
        .first()
    )
    if clash:
        raise ValidationError({"min_score": f"Rentang bertumpuk dengan predikat {clash.name}."})


def predicate_for(predicates, score):
    """`predicates` = daftar Predicate sekolah (sudah diambil sekali)."""
    if score is None:
        return None
    return next((p for p in predicates if p.min_score <= score <= p.max_score), None)


@transaction.atomic
def create_starters(school):
    """Isi awal predikat & kelompok mapel jika masih kosong. Mengembalikan jumlah yang dibuat."""
    created = 0
    if not Predicate.objects.filter(school=school).exists():
        for name, low, high in STARTER_PREDICATES:
            Predicate.objects.create(school=school, name=name, min_score=low, max_score=high)
            created += 1
    if not SubjectGroup.objects.filter(school=school).exists():
        for order, name in enumerate(STARTER_SUBJECT_GROUPS, start=1):
            SubjectGroup.objects.create(school=school, name=name, order=order)
            created += 1
    return created


# --- Bobot nilai per mapel (RPT-C01) ---


def clean_weights(value):
    """[{label, title_contains, weight}] dengan total bobot 100; kosong = nilai diisi manual."""
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise ValidationError("Bobot harus berupa daftar komponen.")
    cleaned = []
    for item in value:
        if not isinstance(item, dict):
            raise ValidationError("Setiap komponen bobot harus berisi label, kata judul, dan bobot.")
        label = str(item.get("label", "")).strip()
        title = str(item.get("title_contains", "")).strip()
        weight = item.get("weight")
        if not label:
            raise ValidationError("Label komponen bobot wajib diisi.")
        if not isinstance(weight, int) or isinstance(weight, bool) or not 1 <= weight <= 100:
            raise ValidationError(f"Bobot {label} harus bilangan bulat 1-100.")
        cleaned.append({"label": label, "title_contains": title, "weight": weight})
    if cleaned and sum(c["weight"] for c in cleaned) != 100:
        raise ValidationError("Jumlah bobot semua komponen harus 100.")
    return cleaned


# --- Bank deskripsi ---


@transaction.atomic
def copy_descriptions(program, from_semester, to_semester, year):
    """Salin bank deskripsi dari semester lain jurusan yang sama (mapel dicocokkan lewat mapel LMS).
    Deskripsi yang sudah ada di semester tujuan tidak ditimpa. Mengembalikan jumlah yang disalin."""
    if from_semester == to_semester:
        raise ValidationError({"from_semester": "Semester asal dan tujuan sama."})
    ensure_structure_editable(program, to_semester, year)
    targets = {
        c.subject_id: c
        for c in Curriculum.objects.filter(program=program, semester_number=to_semester, academic_year=year)
    }
    existing = set(
        DescriptionBank.objects.filter(
            program=program, semester_number=to_semester, academic_year=year
        ).values_list("curriculum_id", "predicate_id")
    )
    copied = 0
    sources = DescriptionBank.objects.filter(
        program=program, semester_number=from_semester, academic_year=year
    ).select_related("curriculum")
    for source in sources:
        if source.curriculum_id is None:
            target_id = None
        else:
            target = targets.get(source.curriculum.subject_id)
            if target is None:
                continue
            target_id = target.id
        if (target_id, source.predicate_id) in existing:
            continue
        DescriptionBank.objects.create(
            school=program.school,
            program=program,
            semester_number=to_semester,
            academic_year=year,
            curriculum_id=target_id,
            predicate_id=source.predicate_id,
            text=source.text,
        )
        copied += 1
    return copied


# --- Struktur & bank deskripsi per tahun ajaran ---


def final_groups(program, semester_number, year):
    """Nama rombel yang rapornya sudah Final memakai struktur jurusan-semester-tahun ini."""
    levels = list(program.school.grades)
    index = (semester_number - 1) // 2
    if index >= len(levels):
        return []
    groups = ClassGroup.objects.filter(program=program, academic_year=year, grade=levels[index])
    names = dict(groups.values_list("id", "name"))
    states = locks.state_map(class_group__in=groups, term__semester=2 - semester_number % 2)
    return sorted({names[group] for (group, _), state in states.items() if state == ReportState.FINAL})


def subject_teachers(school, term):
    """Guru tiap mapel per tingkat di semester itu, semua jurusan digabung (RPT-A10). `teachers` = guru di struktur
    kurikulum; `lms_teachers` = pengampu di kelas LMS, dipakai untuk baris struktur yang gurunya kosong."""
    levels = list(school.grades)
    groups = {}
    for group in ClassGroup.objects.filter(school=school, academic_year=term.academic_year):
        groups.setdefault((group.program_id, group.grade), []).append(group.classroom_id)
    taught = {}
    for classroom, subject, name in TeachingAssignment.objects.filter(classroom__school=school).values_list(
        "classroom_id", "subject_id", "teacher__full_name"
    ):
        taught.setdefault((classroom, subject), set()).add(name)
    rows = {}
    for item in (
        Curriculum.objects.filter(school=school, academic_year=term.academic_year)
        .select_related("subject", "teacher", "program")
        .order_by("semester_number", "subject__name", "program__order", "id")
    ):
        index = (item.semester_number - 1) // 2
        if item.semester_number % 2 != term.semester % 2 or index >= len(levels):
            continue
        classrooms = groups.get((item.program_id, levels[index]))
        if not classrooms:
            continue  # jurusan tanpa rombel di tingkat ini
        row = rows.setdefault(
            (item.semester_number, item.subject_id),
            {"grade": levels[index], "semester_number": item.semester_number, "subject_name": item.subject.name,
             "curricula": [], "programs": [], "teachers": set(), "lms_teachers": set(), "missing": 0},
        )  # fmt: skip
        row["curricula"].append(item.id)
        row["programs"].append(item.program.code)
        if item.teacher:
            row["teachers"].add(item.teacher.full_name)
            continue
        for classroom in classrooms:
            names = taught.get((classroom, item.subject_id), set())
            row["lms_teachers"] |= names
            row["missing"] += not names
    return [
        {**row, "teachers": sorted(row["teachers"]), "lms_teachers": sorted(row["lms_teachers"])}
        for row in rows.values()
    ]


@transaction.atomic
def assign_teacher(school, curriculum_ids, teacher):
    """Isi guru banyak baris struktur sekaligus (teacher None = ikut kelas LMS). Semua atau tidak sama sekali."""
    items = list(Curriculum.objects.filter(school=school, pk__in=curriculum_ids).select_related("program"))
    if not items or len(items) != len(set(curriculum_ids)):
        raise ValidationError({"curricula": "Pilih mapel dari struktur kurikulum sekolah ini."})
    for program, number, year in {(i.program, i.semester_number, i.academic_year) for i in items}:
        ensure_structure_editable(program, number, year)
    for item in items:
        if item.teacher_id != (teacher.id if teacher else None):
            item.teacher = teacher
            item.save(update_fields=["teacher"])
    return len(items)


def ensure_structure_editable(program, semester_number, year):
    """Mapel & kalimat yang sudah tercetak di rapor Final tidak boleh berubah."""
    names = final_groups(program, semester_number, year)
    if names:
        raise ValidationError(
            {
                "detail": f"Rapor {', '.join(names)} semester {semester_number} ({year}) sudah Final. Buka kuncinya dulu di "
                "Status & Validasi untuk mengubah struktur kurikulum atau bank deskripsinya."
            }
        )


@transaction.atomic
def copy_year(school, from_year, to_year):
    """Salin struktur & bank deskripsi semua jurusan dan semester ke tahun lain. Yang sudah ada di tahun tujuan tidak
    ditimpa; jurusan-semester yang rapornya sudah Final dilewati. Guru yang sudah tidak aktif tidak ikut disalin.
    """
    if from_year == to_year:
        raise ValidationError({"from_year": "Tahun asal dan tujuan sama."})
    result = {"curricula": 0, "descriptions": 0, "locked": 0}
    locked = {}

    def is_locked(program, number):
        key = (program.id, number)
        if key not in locked:
            locked[key] = bool(final_groups(program, number, to_year))
        return locked[key]

    targets = {
        (c.program_id, c.semester_number, c.subject_id): c
        for c in Curriculum.objects.filter(school=school, academic_year=to_year)
    }
    pairs = {}
    for source in Curriculum.objects.filter(school=school, academic_year=from_year).select_related(
        "program__school", "teacher"
    ):
        if is_locked(source.program, source.semester_number):
            continue
        key = (source.program_id, source.semester_number, source.subject_id)
        if key not in targets:
            targets[key] = Curriculum.objects.create(
                school=school, program=source.program, semester_number=source.semester_number,
                subject_id=source.subject_id, subject_group_id=source.subject_group_id, leger_code=source.leger_code,
                order=source.order, weights=source.weights, academic_year=to_year,
                teacher=source.teacher if source.teacher and source.teacher.is_active else None,
            )  # fmt: skip
            result["curricula"] += 1
        pairs[source.id] = targets[key].id
    bank = DescriptionBank.objects.filter(school=school)
    existing = set(
        bank.filter(academic_year=to_year).values_list(
            "program_id", "semester_number", "curriculum_id", "predicate_id"
        )
    )
    for source in bank.filter(academic_year=from_year).select_related("program__school"):
        if is_locked(source.program, source.semester_number):
            continue
        target = pairs[source.curriculum_id] if source.curriculum_id else None
        if (source.program_id, source.semester_number, target, source.predicate_id) in existing:
            continue
        DescriptionBank.objects.create(
            school=school, program=source.program, semester_number=source.semester_number, curriculum_id=target,
            predicate_id=source.predicate_id, academic_year=to_year, text=source.text,
        )  # fmt: skip
        result["descriptions"] += 1
    result["locked"] = sum(locked.values())
    return result
