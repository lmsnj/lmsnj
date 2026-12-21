"""Bank Soal panitia ujian (admin & guru panitia), baca saja.

Semua soal dari semua asesmen sekolah dikumpulkan per PAKET: asesmen-asesmen dengan mapel dan isi soal
yang sama persis (biasanya hasil "Salin ke Kelas Lain") dianggap satu paket, jadi satu soal yang dipakai
di 4 kelas tampil sekali dan analisisnya memakai jawaban siswa dari keempat kelas itu.

Analisis butir soal (hanya pengerjaan PERTAMA yang sudah dikumpulkan; remedial tidak dihitung agar soal
tidak terlihat lebih mudah karena siswa mengulang):
- Tingkat kesukaran (P) = rata-rata poin yang didapat / poin soal x 100. Makin kecil = makin sulit.
  Batas sulit/mudah diambil dari pengaturan `ujian.batas_sulit` dan `ujian.batas_mudah`.
- Daya beda (D) = P kelompok atas (27% nilai tertinggi) - P kelompok bawah (27% terendah), skala -100..100.
  Butir dengan D kecil tidak membedakan siswa yang paham dan yang belum (perlu ditinjau). Butuh minimal
  `MIN_FOR_DISCRIMINATION` siswa.
- Sebaran jawaban PG: berapa siswa memilih tiap pilihan (pengecoh yang paling sering dipilih = bahan bahas).
"""

import io
import json
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from apps.common.excel import fill_data_sheet
from apps.school_settings.services import SettingReader

from .exam_recap import _year, years_of
from .images import images_data
from .models import INTERACTIVE_KINDS, Answer, Assessment, Attempt, QuestionKind, ScoringMode, TextDirection
from .question_import import COLUMNS, LETTERS, SHEET

EASY, MEDIUM, HARD = "easy", "medium", "hard"
LEVEL_LABELS = {EASY: "Mudah", MEDIUM: "Sedang", HARD: "Sulit"}
MIN_FOR_DISCRIMINATION = 10  # di bawah ini kelompok atas/bawah terlalu kecil untuk dibandingkan
GROUP_SHARE = Decimal("0.27")  # 27% teratas & terbawah (aturan umum analisis butir soal)

IMPORT_KINDS = {
    QuestionKind.CHOICE: "pg",
    QuestionKind.MULTIPLE: "pg kompleks",
    QuestionKind.CATEGORY: "kategori",
    QuestionKind.ESSAY: "esai",
    QuestionKind.FILL_BLANK: "isian",
    QuestionKind.DRAG_DROP: "seret",
    QuestionKind.MATCHING: "jodohkan",
}
DIRECTIONS = {TextDirection.AUTO: "otomatis", TextDirection.RTL: "rtl", TextDirection.LTR: "ltr"}


# ---------------------------------------------------------------- aturan (pengaturan sekolah)


def thresholds(school, subject_id=None):
    """Batas tingkat kesukaran & daya beda (skala 100) dari Pengaturan Pembelajaran (boleh per mapel)."""
    reader = SettingReader(school)
    hard = reader.get("ujian.batas_sulit", subject=subject_id)
    easy = reader.get("ujian.batas_mudah", subject=subject_id)
    return {
        "hard": min(hard, easy),
        "easy": max(hard, easy),
        "discrimination": reader.get("ujian.batas_daya_beda", subject=subject_id),
    }


def difficulty_level(p, limits):
    """P (0-100) -> sulit / sedang / mudah. P < batas sulit = sulit, P > batas mudah = mudah."""
    if p is None:
        return None
    if p < limits["hard"]:
        return HARD
    if p > limits["easy"]:
        return EASY
    return MEDIUM


# ---------------------------------------------------------------- paket soal


def fingerprint(questions):
    """Isi soal yang menentukan "paket sama": jenis, stimulus, pertanyaan, pilihan, dan kunci (urut)."""
    return tuple(
        (
            q.kind,
            q.stimulus.strip(),
            q.text.strip(),
            json.dumps(q.choices, ensure_ascii=False, sort_keys=True),
            q.correct_choice,
            json.dumps(q.correct_choices),
            json.dumps(
                q.answer_key.get("spec") if q.answer_key else None, ensure_ascii=False, sort_keys=True
            ),
        )
        for q in questions
    )


def _assessments(school, year, q=""):
    return (
        Assessment.objects.filter(
            teaching_assignment__classroom__school=school,
            teaching_assignment__classroom__academic_year=year,
            title__icontains=q.strip(),
        )
        .select_related(
            "teaching_assignment__subject", "teaching_assignment__classroom", "teaching_assignment__teacher"
        )
        .prefetch_related("questions__images")
        .order_by("-is_published", "id")
    )


def group_packages(assessments):
    """[asesmen] -> [[asesmen satu paket]]; asesmen tanpa soal dilewati. Asesmen pertama tiap paket
    (terbit dulu, lalu id terkecil) menjadi wakil paket (id paket)."""
    packages = {}
    for assessment in assessments:
        questions = list(assessment.questions.all())
        if not questions:
            continue
        key = (assessment.teaching_assignment.subject_id, fingerprint(questions))
        packages.setdefault(key, []).append(assessment)
    return list(packages.values())


def first_attempts(assessments):
    """Pengerjaan pertama yang sudah dikumpulkan (bukan remedial) dari asesmen-asesmen ini."""
    return Attempt.objects.filter(assessment__in=assessments, number=1, submitted_at__isnull=False)


def _question_sums(assessments):
    """{question_id: [jumlah poin, jumlah jawaban yang sudah bernilai]} dalam satu query."""
    sums = {}
    for question_id, points in Answer.objects.filter(
        attempt__in=first_attempts(assessments), points__isnull=False
    ).values_list("question_id", "points"):
        item = sums.setdefault(question_id, [Decimal(0), 0])
        item[0] += points
        item[1] += 1
    return sums


def _percent(value):
    return float(round(value * 100, 1))


def _summary(package, sums, limits):
    """Ringkasan satu paket untuk daftar: jumlah soal per tingkat kesukaran."""
    counts = {EASY: 0, MEDIUM: 0, HARD: 0, None: 0}
    copies = [list(a.questions.all()) for a in package]
    for position, question in enumerate(copies[0]):
        total, answered = Decimal(0), 0
        for questions in copies:
            points, n = sums.get(questions[position].id, (Decimal(0), 0))
            total += points
            answered += n
        p = _percent(total / (answered * question.points)) if answered and question.points else None
        counts[difficulty_level(p, limits)] += 1
    return {"easy": counts[EASY], "medium": counts[MEDIUM], "hard": counts[HARD], "unanalyzed": counts[None]}


def _package_info(package):
    first = package[0]
    ta = first.teaching_assignment
    questions = list(first.questions.all())
    teachers = sorted({a.teaching_assignment.teacher.full_name for a in package})
    classrooms = sorted(
        (
            {
                "id": a.teaching_assignment.classroom_id,
                "name": a.teaching_assignment.classroom.name,
                "grade": a.teaching_assignment.classroom.grade,
                "assessment": a.id,
                "is_published": a.is_published,
            }
            for a in package
        ),
        key=lambda c: c["name"],
    )
    return {
        "id": first.id,
        "title": first.title,
        "subject": {"id": ta.subject_id, "name": ta.subject.name},
        "academic_year": ta.classroom.academic_year,
        "grades": sorted({c["grade"] for c in classrooms}),
        "teachers": teachers,
        "classrooms": classrooms,
        "question_count": len(questions),
        "total_points": sum(q.points for q in questions),
        "missing_keys": sum(1 for q in questions if not q.has_answer_key),
        "kinds": sorted({q.kind for q in questions}),
        "is_published": any(a.is_published for a in package),
        "due_at": max(a.due_at for a in package),
    }


def question_bank(school, year=None, q=""):
    """Daftar paket soal sekolah (satu tahun ajaran), urut mapel lalu judul."""
    if school is None:  # Super Admin belum membuka sekolah
        return {"academic_year": "", "years": [], "q": q, "packages": []}
    year = _year(school, year)
    packages = group_packages(_assessments(school, year, q))
    all_assessments = [a for package in packages for a in package]
    sums = _question_sums(all_assessments)
    respondents = {}
    for assessment_id in first_attempts(all_assessments).values_list("assessment_id", flat=True):
        respondents[assessment_id] = respondents.get(assessment_id, 0) + 1
    rows = []
    for package in packages:
        limits = thresholds(school, package[0].teaching_assignment.subject_id)
        info = _package_info(package)
        info["respondents"] = sum(respondents.get(a.id, 0) for a in package)
        info["difficulty"] = _summary(package, sums, limits)
        rows.append(info)
    rows.sort(key=lambda r: (r["subject"]["name"].lower(), r["title"].lower(), r["grades"], r["id"]))
    return {"academic_year": year, "years": years_of(school), "q": q, "packages": rows}


def package_of(assessment):
    """Semua asesmen satu paket dengan `assessment` (mapel, tahun ajaran, dan isi soal sama)."""
    ta = assessment.teaching_assignment
    candidates = (
        Assessment.objects.filter(
            teaching_assignment__subject_id=ta.subject_id,
            teaching_assignment__classroom__school_id=ta.classroom.school_id,
            teaching_assignment__classroom__academic_year=ta.classroom.academic_year,
        )
        .select_related(
            "teaching_assignment__subject", "teaching_assignment__classroom", "teaching_assignment__teacher"
        )
        .prefetch_related("questions__images")
        .order_by("-is_published", "id")
    )
    mine = fingerprint(assessment.questions.all())
    return [a for a in candidates if fingerprint(a.questions.all()) == mine]


# ---------------------------------------------------------------- analisis butir


def _discrimination(ratios_by_attempt, totals):
    """D = rata-rata rasio kelompok atas - kelompok bawah (27%). `ratios_by_attempt` = {attempt: rasio 0-1}
    untuk satu soal; `totals` = {attempt: nilai total} untuk mengurutkan siswa."""
    ranked = sorted(totals, key=lambda attempt: totals[attempt], reverse=True)
    if len(ranked) < MIN_FOR_DISCRIMINATION:
        return None
    size = max(1, int(len(ranked) * GROUP_SHARE))
    upper = [ratios_by_attempt[a] for a in ranked[:size] if a in ratios_by_attempt]
    lower = [ratios_by_attempt[a] for a in ranked[-size:] if a in ratios_by_attempt]
    if not upper or not lower:
        return None
    return _percent(sum(upper) / len(upper) - sum(lower) / len(lower))


def analyze(package, limits):
    """Analisis tiap posisi soal paket memakai jawaban pengerjaan pertama di semua kelasnya."""
    copies = [list(a.questions.all()) for a in package]
    position_of = {question.id: index for questions in copies for index, question in enumerate(questions)}
    answers = list(
        Answer.objects.filter(attempt__in=first_attempts(package)).values(
            "attempt_id", "question_id", "points", "choice", "choices", "text"
        )
    )
    totals = {}
    for answer in answers:
        if answer["points"] is not None:
            totals[answer["attempt_id"]] = totals.get(answer["attempt_id"], Decimal(0)) + answer["points"]
    by_position = {}
    for answer in answers:
        position = position_of.get(answer["question_id"])
        if position is not None:
            by_position.setdefault(position, []).append(answer)

    results = []
    for position, question in enumerate(copies[0]):
        rows = by_position.get(position, [])
        graded = [r for r in rows if r["points"] is not None]
        ratios = {
            r["attempt_id"]: min(Decimal(1), r["points"] / question.points) if question.points else Decimal(0)
            for r in graded
        }
        p = _percent(sum(ratios.values()) / len(ratios)) if ratios else None
        d = _discrimination(ratios, totals)
        item = {
            "respondents": len(rows),
            "graded": len(graded),
            "correct": sum(1 for r in graded if question.points and r["points"] >= question.points),
            "p": p,
            "level": difficulty_level(p, limits),
            "discrimination": d,
            "low_discrimination": d is not None and d < limits["discrimination"],
            "choice_counts": None,
            "blank": None,
        }
        if question.kind == QuestionKind.CHOICE:
            counts = [0] * len(question.choices)
            blank = 0
            for r in rows:
                if r["choice"] is None or not 0 <= r["choice"] < len(counts):
                    blank += 1
                else:
                    counts[r["choice"]] += 1
            item["choice_counts"], item["blank"] = counts, blank
        elif question.kind == QuestionKind.ESSAY:
            item["blank"] = sum(1 for r in rows if not r["text"].strip())
        results.append(item)
    return results


# ---------------------------------------------------------------- tampilan kunci (layar & Excel)


def _letters(indexes):
    return ", ".join(LETTERS[i] if 0 <= i < len(LETTERS) else str(i + 1) for i in indexes)


def import_fields(question):
    """Soal -> isian kolom template impor soal (lihat question_import.COLUMNS), agar file Bank Soal bisa
    langsung diimpor lagi ke asesmen lain. Gambar tidak ikut (nama file gambar tidak disimpan)."""
    spec = (question.answer_key or {}).get("spec") or {}
    choices = [str(c) for c in question.choices]
    text, key, labels = question.text, "", ""
    if question.kind == QuestionKind.CHOICE and question.correct_choice is not None:
        key = _letters([question.correct_choice])
    elif question.kind == QuestionKind.MULTIPLE:
        key = _letters(question.correct_choices)
    elif question.kind == QuestionKind.CATEGORY:
        names = question.category_labels or ["Benar", "Salah"]
        labels = " / ".join(names)
        key = ", ".join(
            names[i] if i is not None and 0 <= i < len(names) else "?" for i in question.correct_choices
        )
    elif question.kind in (QuestionKind.FILL_BLANK, QuestionKind.DRAG_DROP):
        text = spec.get("template", "")
        choices = (
            [str(d) for d in spec.get("distractors", [])] if question.kind == QuestionKind.DRAG_DROP else []
        )
    elif question.kind == QuestionKind.MATCHING:
        text = question.text or spec.get("prompt", "") or "Pasangkan dengan tepat."
        choices = [f"{p.get('left', '')} = {p.get('right', '')}" for p in spec.get("pairs", [])]
        choices += [f"= {d}" for d in spec.get("distractors", [])]
    scoring = ""
    if question.kind in INTERACTIVE_KINDS:
        scoring = "semua" if question.scoring_mode == ScoringMode.ALL_OR_NOTHING else "sebagian"
    return {
        "kind": IMPORT_KINDS.get(question.kind, question.kind),
        "group": question.group,
        "stimulus": question.stimulus,
        "text": text,
        "direction": DIRECTIONS.get(question.text_direction, "otomatis"),
        "points": question.points,
        "choices": choices,
        "key": key,
        "labels": labels,
        "scoring": scoring,
    }


def key_text(question):
    """Kunci untuk dibaca manusia (layar & lembar Analisis)."""
    fields = import_fields(question)
    if question.kind in (QuestionKind.FILL_BLANK, QuestionKind.DRAG_DROP):
        return fields["text"]  # jawaban ada di [[...]]
    if question.kind == QuestionKind.MATCHING:
        return "; ".join(c for c in fields["choices"] if not c.startswith("="))
    if question.kind == QuestionKind.ESSAY:
        return "(dinilai guru)"
    if question.kind == QuestionKind.INTERACTIVE_VIDEO:
        return "(checkpoint video)"
    return fields["key"] or "(belum ada kunci)"


# ---------------------------------------------------------------- rincian paket


def package_detail(assessment):
    package = package_of(assessment)
    school = assessment.teaching_assignment.classroom.school
    limits = thresholds(school, assessment.teaching_assignment.subject_id)
    info = _package_info(package)
    respondents = first_attempts(package)
    info["respondents"] = respondents.count()
    scores = [s for s in respondents.values_list("score", flat=True) if s is not None]
    info["average"] = (
        _percent(sum(scores) / len(scores) / info["total_points"])
        if scores and info["total_points"]
        else None
    )
    info["thresholds"] = limits
    analysis = analyze(package, limits)
    questions = []
    for number, (question, stats) in enumerate(zip(package[0].questions.all(), analysis), start=1):
        questions.append(
            {
                "number": number,
                "id": question.id,
                "kind": question.kind,
                "kind_label": question.get_kind_display(),
                "group": question.group,
                "stimulus": question.stimulus,
                "text": question.text,
                "text_direction": question.text_direction,
                "points": question.points,
                "choices": question.choices,
                "correct_choice": question.correct_choice,
                "correct_choices": question.correct_choices,
                "category_labels": question.category_labels,
                "key_text": key_text(question),
                "has_answer_key": question.has_answer_key,
                "images": images_data(question),
                "analysis": stats,
            }
        )
    info["questions"] = questions
    counts = {EASY: 0, MEDIUM: 0, HARD: 0}
    for item in questions:
        if item["analysis"]["level"]:
            counts[item["analysis"]["level"]] += 1
    info["difficulty"] = {
        **counts,
        "unanalyzed": len(questions) - sum(counts.values()),
        "low_discrimination": sum(1 for item in questions if item["analysis"]["low_discrimination"]),
    }
    return info


# ---------------------------------------------------------------- Excel


def _header(sheet, labels, widths):
    sheet.append(labels)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F8A4C")
        cell.alignment = Alignment(horizontal="center", wrap_text=True, vertical="center")
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = width
    sheet.freeze_panes = "A2"


LEVEL_FILLS = {
    HARD: PatternFill("solid", fgColor="FEE2E2"),
    MEDIUM: PatternFill("solid", fgColor="FEF3C7"),
    EASY: PatternFill("solid", fgColor="DCFCE7"),
}


def package_xlsx(detail, questions):
    """Lembar "Soal" (format template impor soal, bisa langsung diimpor ke asesmen lain), "Analisis"
    (kesukaran, daya beda, sebaran jawaban), dan "Info". `questions` = objek Question urut nomor."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = SHEET
    rows = [q for q in questions if q.kind in IMPORT_KINDS]
    fill_data_sheet(workbook, sheet, COLUMNS, max_rows=max(len(rows), 1))
    for row_number, question in enumerate(rows, start=2):
        fields = import_fields(question)
        values = {
            **{k: fields[k] for k in ("kind", "group", "stimulus", "text", "direction", "points", "key")},
            "labels": fields["labels"],
            "scoring": fields["scoring"],
        }
        for index, letter in enumerate(LETTERS):
            values[f"choice_{letter}"] = fields["choices"][index] if index < len(fields["choices"]) else ""
        for column_number, column in enumerate(COLUMNS, start=1):
            value = values.get(column.key, "")
            cell = sheet.cell(row=row_number, column=column_number, value=value if value != "" else None)
            if isinstance(value, str) and value:
                cell.data_type = "s"  # teks apa adanya: "= miring" (pengecoh jodohkan) bukan rumus Excel
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    analysis = workbook.create_sheet("Analisis")
    max_choices = max((len(item["choices"]) for item in detail["questions"]), default=0)
    letters = LETTERS[: max(max_choices, 0)]
    _header(
        analysis,
        [
            "No",
            "Jenis",
            "Pertanyaan",
            "Kunci",
            "Poin",
            "Menjawab",
            "Benar",
            "Kesukaran (P)",
            "Tingkat",
            "Daya Beda (D)",
            "Perlu Ditinjau",
            *[f"Pilih {x}" for x in letters],
            "Kosong",
        ],
        [5, 14, 60, 18, 6, 10, 8, 12, 10, 12, 12, *[8] * len(letters), 8],
    )
    for item in detail["questions"]:
        stats = item["analysis"]
        counts = stats["choice_counts"] or []
        analysis.append(
            [
                item["number"],
                item["kind_label"],
                item["text"] or item["key_text"],
                item["key_text"],
                item["points"],
                stats["respondents"],
                stats["correct"],
                stats["p"],
                LEVEL_LABELS.get(stats["level"], "-"),
                stats["discrimination"],
                "Ya" if stats["low_discrimination"] else "",
                *[counts[i] if i < len(counts) else None for i in range(len(letters))],
                stats["blank"],
            ]
        )
        row = analysis.max_row
        for cell in analysis[row]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        if stats["level"]:
            analysis.cell(row=row, column=9).fill = LEVEL_FILLS[stats["level"]]

    info = workbook.create_sheet("Info")
    limits = detail["thresholds"]
    lines = [
        ("Mapel", detail["subject"]["name"]),
        ("Judul", detail["title"]),
        ("Tahun ajaran", detail["academic_year"]),
        ("Guru", ", ".join(detail["teachers"])),
        ("Kelas", ", ".join(c["name"] for c in detail["classrooms"])),
        ("Jumlah soal", detail["question_count"]),
        (
            "Siswa dianalisis",
            f"{detail['respondents']} (pengerjaan pertama yang dikumpulkan; remedial tidak dihitung)",
        ),
        ("Rata-rata nilai", detail["average"]),
        ("", ""),
        ("Kesukaran (P)", "rata-rata poin didapat / poin soal x 100; makin kecil makin sulit."),
        ("Tingkat", f"Sulit jika P < {limits['hard']}, Mudah jika P > {limits['easy']}, selain itu Sedang."),
        (
            "Daya beda (D)",
            "P 27% siswa nilai tertinggi - P 27% terendah. "
            f"D < {limits['discrimination']} = perlu ditinjau (soal tidak membedakan siswa paham & belum).",
        ),
        ("", f"Daya beda dihitung jika minimal {MIN_FOR_DISCRIMINATION} siswa."),
        (
            "Lembar Soal",
            "format template impor soal: bisa langsung diimpor ke asesmen lain. Gambar dan "
            "soal video interaktif tidak ikut.",
        ),
    ]
    for label, value in lines:
        info.append([label, value])
        info.cell(row=info.max_row, column=1).font = Font(bold=True)
    info.column_dimensions["A"].width = 20
    info.column_dimensions["B"].width = 100

    workbook.active = workbook.index(analysis)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
