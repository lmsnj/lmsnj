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
from math import sqrt

from django.db.models import Count, Sum
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from apps.common.excel import fill_data_sheet
from apps.school_settings.services import SettingReader

from .exam_recap import _year, years_of
from .images import images_data
from .item_analysis import (
    KEEP,
    REPLACE,
    REVISE,
    VERDICT_LABELS,
    diagnose,
    point_biserial,
    reliability,
    reliability_level,
)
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
        "distractor": reader.get("ujian.batas_pengecoh", subject=subject_id),
        "reliability": reader.get("ujian.batas_reliabilitas", subject=subject_id),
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
    """{question_id: (jumlah poin, jumlah jawaban yang sudah bernilai)}. Dijumlahkan di database karena
    satu masa ujian bisa berisi ratusan ribu jawaban."""
    rows = (
        Answer.objects.filter(attempt__in=first_attempts(assessments), points__isnull=False)
        .order_by()
        .values("question_id")
        .annotate(total=Sum("points"), answered=Count("id"))
    )
    return {row["question_id"]: (row["total"], row["answered"]) for row in rows}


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


def _groups(totals):
    """Kelompok atas & bawah (27% nilai total tertinggi & terendah). Kosong jika siswa terlalu sedikit."""
    ranked = sorted(totals, key=lambda attempt: totals[attempt], reverse=True)
    if len(ranked) < MIN_FOR_DISCRIMINATION:
        return set(), set()
    size = max(1, int(len(ranked) * GROUP_SHARE))
    return set(ranked[:size]), set(ranked[-size:])


def _mean_ratio(ratios, attempts):
    values = [ratios[a] for a in attempts if a in ratios]
    return sum(values) / len(values) if values else None


def _round(value, digits=2):
    return None if value is None else round(value, digits)


def analyze(package, limits):
    """Analisis tiap posisi soal paket memakai jawaban pengerjaan pertama di semua kelasnya.
    -> (daftar analisis per soal, ringkasan paket: reliabilitas, SEM, rekomendasi, rata-rata per kelas)."""
    copies = [list(a.questions.all()) for a in package]
    questions = copies[0]
    k = len(questions)
    position_of = {question.id: index for qs in copies for index, question in enumerate(qs)}
    classroom_of = {a.id: a.teaching_assignment.classroom.name for a in package}
    attempt_class = {
        row["id"]: classroom_of[row["assessment_id"]]
        for row in first_attempts(package).values("id", "assessment_id")
    }
    # scores[attempt][posisi] = poin (Decimal), None = esai belum dinilai; soal tanpa baris jawaban = 0.
    scores = {attempt: [Decimal(0)] * k for attempt in attempt_class}
    choices = {}
    blanks = {}
    for answer in Answer.objects.filter(attempt__in=first_attempts(package)).values(
        "attempt_id", "question_id", "points", "choice", "text"
    ):
        position = position_of.get(answer["question_id"])
        if position is None or answer["attempt_id"] not in scores:
            continue
        scores[answer["attempt_id"]][position] = answer["points"]
        question = questions[position]
        if question.kind == QuestionKind.CHOICE:
            choices[(answer["attempt_id"], position)] = answer["choice"]
            if answer["choice"] is None or not 0 <= answer["choice"] < len(question.choices):
                blanks[position] = blanks.get(position, 0) + 1
        elif question.kind == QuestionKind.ESSAY and not answer["text"].strip():
            blanks[position] = blanks.get(position, 0) + 1

    totals = {a: sum((s for s in row if s is not None), Decimal(0)) for a, row in scores.items()}
    upper, lower = _groups(totals)
    complete = [row for row in scores.values() if None not in row]
    matrix = [[float(s) for s in row] for row in complete]
    enough = len(matrix) >= MIN_FOR_DISCRIMINATION
    stats = reliability(matrix) if enough else None
    alpha = stats["alpha"] if stats else None
    r_values = point_biserial(matrix) if enough else [None] * k

    results = []
    for position, question in enumerate(questions):
        ratios = {}
        for attempt, row in scores.items():
            if row[position] is not None:
                ratios[attempt] = (
                    min(Decimal(1), row[position] / question.points) if question.points else Decimal(0)
                )
        p = _percent(sum(ratios.values()) / len(ratios)) if ratios else None
        top, bottom = _mean_ratio(ratios, upper), _mean_ratio(ratios, lower)
        d = _percent(top - bottom) if top is not None and bottom is not None else None
        by_class = {}
        for attempt, ratio in ratios.items():
            by_class.setdefault(attempt_class[attempt], []).append(ratio)
        item = {
            "respondents": len(scores),
            "graded": len(ratios),
            "correct": sum(1 for ratio in ratios.values() if ratio >= 1),
            "p": p,
            "level": difficulty_level(p, limits),
            "discrimination": d,
            "r": _round(r_values[position]),
            "alpha_if_deleted": _round(stats["alpha_if_deleted"][position] if stats else None),
            "by_class": [
                {"classroom": name, "p": _percent(sum(values) / len(values)), "n": len(values)}
                for name, values in sorted(by_class.items())
            ],
            "options": None,
            "choice_counts": None,
            "blank": (
                blanks.get(position, 0)
                if question.kind in (QuestionKind.CHOICE, QuestionKind.ESSAY)
                else None
            ),
            "enough": len(ratios) >= MIN_FOR_DISCRIMINATION,
        }
        if question.kind == QuestionKind.CHOICE:
            options = [
                {"index": i, "correct": i == question.correct_choice, "count": 0, "upper": 0, "lower": 0}
                for i in range(len(question.choices))
            ]
            for (attempt, pos), choice in choices.items():
                if pos != position or choice is None or not 0 <= choice < len(options):
                    continue
                options[choice]["count"] += 1
                options[choice]["upper"] += attempt in upper
                options[choice]["lower"] += attempt in lower
            for option in options:
                option["share"] = _percent(Decimal(option["count"]) / len(scores)) if scores else 0
            item["options"] = options
            item["choice_counts"] = [o["count"] for o in options]
        verdict, findings = diagnose(item, limits, _round(alpha))
        item["verdict"], item["findings"] = verdict, findings
        item["low_discrimination"] = any(f["code"] in ("low_discrimination", "negative") for f in findings)
        results.append(item)

    total_points = sum(q.points for q in questions)
    class_scores = {}
    for attempt, total in totals.items():
        class_scores.setdefault(attempt_class[attempt], []).append(total)
    summary = {
        "complete": len(matrix),
        "alpha": _round(alpha),
        "reliability_level": reliability_level(alpha, limits["reliability"] / 100),
        "reliable": alpha is not None and alpha * 100 >= limits["reliability"],
        # SEM & simpangan baku dalam skala nilai 100 agar mudah dibaca.
        "sem": (
            round(stats["sd"] * sqrt(max(0.0, 1 - alpha)) * 100 / total_points, 1)
            if stats and alpha is not None and total_points
            else None
        ),
        "sd": round(stats["sd"] * 100 / total_points, 1) if stats and total_points else None,
        "verdicts": {v: sum(1 for item in results if item["verdict"] == v) for v in (KEEP, REVISE, REPLACE)},
        "by_class": [
            {
                "classroom": name,
                "n": len(values),
                "average": _percent(sum(values) / len(values) / total_points) if total_points else None,
            }
            for name, values in sorted(class_scores.items())
        ],
    }
    return results, summary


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
    analysis, summary = analyze(package, limits)
    info["reliability"] = summary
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
        **{f"verdict_{key}": value for key, value in summary["verdicts"].items()},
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


VERDICT_FILLS = {
    KEEP: PatternFill("solid", fgColor="DCFCE7"),
    REVISE: PatternFill("solid", fgColor="FEF3C7"),
    REPLACE: PatternFill("solid", fgColor="FEE2E2"),
}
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
            "Point-biserial (r)",
            "Alpha jika Dibuang",
            "Rekomendasi",
            "Temuan",
            *[f"Pilih {x}" for x in letters],
            "Kosong",
            "Kesukaran per Kelas",
        ],
        [5, 14, 50, 18, 6, 10, 8, 12, 10, 12, 12, 12, 16, 60, *[8] * len(letters), 8, 40],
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
                stats["r"],
                stats["alpha_if_deleted"],
                VERDICT_LABELS.get(stats["verdict"], "-"),
                "\n".join(f"- {f['text']}" for f in stats["findings"]),
                *[counts[i] if i < len(counts) else None for i in range(len(letters))],
                stats["blank"],
                "; ".join(f"{c['classroom']} {c['p']}" for c in stats["by_class"]),
            ]
        )
        row = analysis.max_row
        for cell in analysis[row]:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        if stats["level"]:
            analysis.cell(row=row, column=9).fill = LEVEL_FILLS[stats["level"]]
        if stats["verdict"]:
            analysis.cell(row=row, column=13).fill = VERDICT_FILLS[stats["verdict"]]

    info = workbook.create_sheet("Info")
    limits = detail["thresholds"]
    summary = detail["reliability"]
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
        (
            "Reliabilitas",
            (
                f"alpha {summary['alpha']} ({summary['reliability_level']}); SEM {summary['sem']} poin skala 100"
                if summary["alpha"] is not None
                else f"belum dihitung (perlu minimal {MIN_FOR_DISCRIMINATION} siswa yang semua jawabannya sudah dinilai)"
            ),
        ),
        (
            "Rekomendasi",
            f"{summary['verdicts'][KEEP]} soal pakai lagi, {summary['verdicts'][REVISE]} perbaiki, "
            f"{summary['verdicts'][REPLACE]} ganti / cek kunci",
        ),
        ("Rata-rata per kelas", "; ".join(f"{c['classroom']} {c['average']}" for c in summary["by_class"])),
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
            "Point-biserial (r)",
            "korelasi skor soal dengan skor total tanpa soal itu (-1..1), memakai semua siswa. Negatif = siswa "
            "pintar justru lebih banyak salah (cek kunci).",
        ),
        (
            "Reliabilitas (alpha)",
            f"Cronbach alpha / KR-20, 0..1; baik jika >= {limits['reliability'] / 100:.2f}. SEM = perkiraan "
            "meleset-nya nilai siswa karena tes tidak sempurna.",
        ),
        ("Pengecoh", f"pilihan salah yang dipilih < {limits['distractor']}% siswa = tidak berfungsi."),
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
