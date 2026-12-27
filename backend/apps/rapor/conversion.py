"""Dua versi nilai rapor (RPT-I01..I05): Nilai Murni (internal) dan Nilai Rapor Resmi (untuk dinas).

- Nilai murni = `ReportGrade.score` (dari asesmen LMS atau input guru). Aturan konversi TIDAK pernah mengubahnya.
- Nilai resmi = `ReportGrade.official_score`, dihitung dari nilai murni lewat rangkaian aturan konversi:
    same           resmi = murni
    min_threshold  jika murni < ambang (`threshold`) maka resmi = `replacement`
    scale          rentang murni [from_min, from_max] dipetakan linear ke [to_min, to_max]
    round          dibulatkan `mode` up (ke atas) / nearest (terdekat, setengah ke atas) ke kelipatan `step`
  Langkah dijalankan berurutan; hasil akhir selalu bilangan bulat 0-100 (setengah ke atas, sama dengan rapor).
- Cakupan: mapel > jurusan > jenjang (tingkat) > sekolah. Yang dipakai = cakupan PALING KHUSUS yang punya rangkaian
  aturan, dan di cakupan itu rangkaian dengan `effective_from` terbaru yang tidak melewati akhir semester nilai itu
  (jadi semester yang sudah lewat tetap memakai aturan lamanya). Tanpa aturan sama sekali = "sama".
- Dihitung ulang otomatis: saat nilai disimpan (`ReportGrade.save` -> `refresh_official`) dan saat aturan berubah
  (`recompute`). Rombel yang sudah Diajukan / Final tidak diubah (dokumen resminya mungkin sudah terbit); nilainya
  dihitung ulang saat rapor dikembalikan / dibuka kuncinya (`recompute` dipanggil dari `report_status`).
- Nilai resmi yang diubah manual (Waka Kurikulum / admin, wajib alasan) tidak ikut dihitung ulang; jika nilai murninya
  berubah sesudahnya, ditandai "perlu ditinjau" (`ReportGrade.official_stale`).
- Setiap perubahan aturan dan nilai resmi manual dicatat di `rpt_audit_log`.
"""

import math
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from rest_framework.exceptions import ValidationError

from . import locks
from .models import (
    AuditLog,
    ConversionKind,
    ConversionRule,
    ConversionScope,
    OfficialSource,
    ReportGrade,
    ReportState,
)

VERSION_PURE = "murni"
VERSION_OFFICIAL = "resmi"
VERSIONS = (VERSION_OFFICIAL, VERSION_PURE)
SCOPE_ORDER = (
    ConversionScope.SUBJECT,
    ConversionScope.PROGRAM,
    ConversionScope.GRADE,
    ConversionScope.SCHOOL,
)
ROUND_MODES = {"up": "ke atas", "nearest": "terdekat"}
MAX_STEPS = 10
PREVIEW_SAMPLES = [0, 30, 45, 46, 50, 60, 70, 75, 83, 90, 100]


def clean_version(value, default=VERSION_OFFICIAL):
    """?versi= dari permintaan: resmi / murni; kosong = `default`."""
    value = (value or "").strip().lower()
    if not value:
        return default
    if value not in VERSIONS:
        raise ValidationError({"versi": "Versi nilai harus 'resmi' atau 'murni'."})
    return value


# --- Langkah aturan (fungsi murni) ---


def _int_param(params, key, label, errors, prefix):
    value = params.get(key)
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        value = int(value.strip())
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 100:
        errors.append(f"{prefix}{label} diisi bilangan bulat 0-100.")
        return None
    return value


def clean_steps(steps):
    """Periksa rangkaian langkah dari formulir: [{kind, params}] -> daftar bersih. Pesan error berbahasa Indonesia."""
    if not isinstance(steps, list) or not steps:
        raise ValidationError({"steps": ["Tambahkan minimal satu langkah aturan."]})
    if len(steps) > MAX_STEPS:
        raise ValidationError({"steps": [f"Maksimal {MAX_STEPS} langkah dalam satu aturan."]})
    errors, cleaned = [], []
    for index, step in enumerate(steps, start=1):
        prefix = f"Langkah {index}: "
        if not isinstance(step, dict) or step.get("kind") not in ConversionKind.values:
            errors.append(f"{prefix}jenis aturan tidak dikenal.")
            continue
        kind, params = step["kind"], step.get("params") or {}
        if not isinstance(params, dict):
            errors.append(f"{prefix}parameter tidak dikenal.")
            continue
        if kind == ConversionKind.SAME:
            cleaned.append({"kind": kind, "params": {}})
        elif kind == ConversionKind.MINIMUM:
            threshold = _int_param(params, "threshold", "Ambang", errors, prefix)
            replacement = _int_param(params, "replacement", "Nilai pengganti", errors, prefix)
            if threshold is not None and replacement is not None:
                cleaned.append({"kind": kind, "params": {"threshold": threshold, "replacement": replacement}})
        elif kind == ConversionKind.SCALE:
            labels = {"from_min": "Murni terendah", "from_max": "Murni tertinggi", "to_min": "Resmi terendah",
                      "to_max": "Resmi tertinggi"}  # fmt: skip
            values = {key: _int_param(params, key, label, errors, prefix) for key, label in labels.items()}
            if None in values.values():
                continue
            if values["from_min"] >= values["from_max"]:
                errors.append(f"{prefix}rentang murni terendah harus lebih kecil dari tertinggi.")
                continue
            if values["to_min"] > values["to_max"]:
                errors.append(f"{prefix}rentang resmi terendah tidak boleh lebih besar dari tertinggi.")
                continue
            cleaned.append({"kind": kind, "params": values})
        elif kind == ConversionKind.ROUND:
            mode = params.get("mode") or "nearest"
            if mode not in ROUND_MODES:
                errors.append(f"{prefix}cara pembulatan harus ke atas atau terdekat.")
                continue
            step_value = params.get("step", 1)
            if isinstance(step_value, str) and step_value.strip().isdigit():
                step_value = int(step_value.strip())
            if not isinstance(step_value, int) or isinstance(step_value, bool) or not 1 <= step_value <= 50:
                errors.append(f"{prefix}kelipatan pembulatan diisi bilangan bulat 1-50.")
                continue
            cleaned.append({"kind": kind, "params": {"mode": mode, "step": step_value}})
    if errors:
        raise ValidationError({"steps": errors})
    return cleaned


def _round_to(value, step, mode):
    units = Decimal(str(value)) / step
    if mode == "up":
        whole = math.ceil(units)
    else:
        whole = int(units.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return Decimal(whole * step)


def apply_steps(score, steps):
    """Nilai murni -> nilai resmi menurut rangkaian `steps` (sudah bersih). None tetap None."""
    if score is None:
        return None
    value = Decimal(score)
    for step in steps:
        kind, params = step["kind"], step["params"]
        if kind == ConversionKind.MINIMUM:
            if value < params["threshold"]:
                value = Decimal(params["replacement"])
        elif kind == ConversionKind.SCALE:
            low, high = Decimal(params["from_min"]), Decimal(params["from_max"])
            clamped = min(max(value, low), high)
            ratio = (clamped - low) / (high - low)
            value = Decimal(params["to_min"]) + ratio * (params["to_max"] - params["to_min"])
        elif kind == ConversionKind.ROUND:
            value = _round_to(value, params["step"], params["mode"])
        value = min(max(value, Decimal(0)), Decimal(100))
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def describe_step(step):
    """Kalimat singkat satu langkah, untuk daftar aturan & catatan log."""
    kind, p = step["kind"], step["params"]
    if kind == ConversionKind.MINIMUM:
        return f"Jika murni < {p['threshold']} maka resmi = {p['replacement']}"
    if kind == ConversionKind.SCALE:
        return f"Skala murni {p['from_min']}-{p['from_max']} menjadi {p['to_min']}-{p['to_max']}"
    if kind == ConversionKind.ROUND:
        return f"Bulatkan {ROUND_MODES[p['mode']]} ke kelipatan {p['step']}"
    return "Sama dengan nilai murni"


def preview(steps, samples=None):
    """[{pure, official}] untuk contoh nilai (pratinjau sebelum disimpan)."""
    cleaned = clean_steps(steps)
    values = []
    for value in samples if samples else PREVIEW_SAMPLES:
        if isinstance(value, str) and value.strip().isdigit():
            value = int(value.strip())
        if (
            isinstance(value, int)
            and not isinstance(value, bool)
            and 0 <= value <= 100
            and value not in values
        ):
            values.append(value)
    return [{"pure": v, "official": apply_steps(v, cleaned)} for v in sorted(values)]


# --- Memilih rangkaian aturan untuk satu nilai ---


def set_key(rule):
    """Kunci satu rangkaian aturan: cakupan + sasaran + tanggal berlaku."""
    return (rule.scope, rule.grade, rule.program_id, rule.subject_id, rule.effective_from)


def target_matches(rule, class_group, subject_id):
    if rule.scope == ConversionScope.SUBJECT:
        return rule.subject_id == subject_id
    if rule.scope == ConversionScope.PROGRAM:
        return rule.program_id == class_group.program_id
    if rule.scope == ConversionScope.GRADE:
        return rule.grade == class_group.grade
    return rule.scope == ConversionScope.SCHOOL


def semester_end(term):
    from .grades import term_window

    return term_window(term)[1].date() - timedelta(days=1)


class RuleBook:
    """Semua aturan satu sekolah, dimuat sekali (satu query) lalu dipakai untuk banyak nilai."""

    def __init__(self, school_id):
        self.sets = {}
        for rule in ConversionRule.objects.filter(school_id=school_id).order_by("order", "id"):
            self.sets.setdefault(set_key(rule), []).append(rule)

    def rules_for(self, class_group, subject_id, term):
        """Langkah-langkah rangkaian yang berlaku; [] = sama dengan nilai murni."""
        end = semester_end(term)
        for scope in SCOPE_ORDER:
            candidates = [
                rules for key, rules in self.sets.items()
                if key[0] == scope and key[4] <= end and target_matches(rules[0], class_group, subject_id)
            ]  # fmt: skip
            if candidates:
                return max(candidates, key=lambda rules: rules[0].effective_from)
        return []

    def steps_for(self, class_group, subject_id, term):
        return [{"kind": r.kind, "params": r.params} for r in self.rules_for(class_group, subject_id, term)]

    def official(self, grade):
        return apply_steps(
            grade.score, self.steps_for(grade.class_group, grade.curriculum.subject_id, grade.term)
        )


def refresh_official(grade, book=None):
    """Isi `official_score` dari nilai murni (dipanggil `ReportGrade.save`). Nilai resmi manual tidak diubah."""
    if grade.official_source == OfficialSource.MANUAL:
        return
    if grade.score is None:
        grade.official_score = None
        return
    book = book or RuleBook(grade.school_id)
    grade.official_score = book.official(grade)


def official_for_pkl(class_group, term, score, book=None):
    """Nilai resmi TP PKL (tidak disimpan): aturan sekolah / jenjang / jurusan rombel (TP PKL bukan mapel)."""
    book = book or RuleBook(class_group.school_id)
    return apply_steps(score, book.steps_for(class_group, None, term))


def locked_pairs(school):
    """{(id rombel, id semester)} yang TIDAK boleh diubah (Diajukan / Final)."""
    return {pair for pair, state in locks.state_map(school=school).items() if state != ReportState.DRAFT}


@transaction.atomic
def recompute(school, class_group=None, term=None):
    """Hitung ulang nilai resmi berdasarkan aturan (nilai murni tidak disentuh). Nilai resmi manual dan rombel yang
    sudah Diajukan / Final dilewati. Mengembalikan {"updated", "manual", "locked"}."""
    book = RuleBook(school.id)
    locked = locked_pairs(school)
    grades_qs = ReportGrade.objects.filter(school=school).select_related("class_group", "curriculum", "term")
    if class_group is not None:
        grades_qs = grades_qs.filter(class_group=class_group)
    if term is not None:
        grades_qs = grades_qs.filter(term=term)
    summary = {"updated": 0, "manual": 0, "locked": 0}
    changed = []
    for grade in grades_qs:
        if grade.official_source == OfficialSource.MANUAL:
            summary["manual"] += 1
            continue
        value = book.official(grade) if grade.score is not None else None
        if value == grade.official_score:
            continue
        if (grade.class_group_id, grade.term_id) in locked:
            summary["locked"] += 1
            continue
        grade.official_score = value
        changed.append(grade)
    # bulk_update tidak memanggil save(), jadi nilai murni & tanggal diubah guru tetap apa adanya
    ReportGrade.objects.bulk_update(changed, ["official_score"], batch_size=500)
    summary["updated"] = len(changed)
    return summary


# --- Rangkaian aturan (simpan / hapus) ---


def clean_target(school, data):
    """Cakupan + sasaran dari formulir -> dict field model."""
    from apps.academics.models import Subject

    from .models import Program

    scope = data.get("scope")
    if scope not in ConversionScope.values:
        raise ValidationError({"scope": "Pilih cakupan aturan."})
    target = {"scope": scope, "grade": "", "program": None, "subject": None}
    if scope == ConversionScope.GRADE:
        grade = str(data.get("grade") or "").strip()
        if grade not in school.grades:
            raise ValidationError({"grade": "Pilih tingkat yang ada di jenjang sekolah ini."})
        target["grade"] = grade
    elif scope == ConversionScope.PROGRAM:
        program = Program.objects.filter(school=school, pk=data.get("program")).first()
        if program is None:
            raise ValidationError({"program": "Pilih jurusan."})
        target["program"] = program
    elif scope == ConversionScope.SUBJECT:
        subject = Subject.objects.filter(school=school, pk=data.get("subject")).first()
        if subject is None:
            raise ValidationError({"subject": "Pilih mapel."})
        target["subject"] = subject
    return target


def target_label(rule_or_target):
    get = rule_or_target.get if isinstance(rule_or_target, dict) else lambda k: getattr(rule_or_target, k)
    scope = get("scope")
    if scope == ConversionScope.GRADE:
        return f"Tingkat {get('grade')}"
    if scope == ConversionScope.PROGRAM:
        return f"Jurusan {get('program').code}"
    if scope == ConversionScope.SUBJECT:
        return f"Mapel {get('subject').name}"
    return "Seluruh sekolah"


def _parse_date(value):
    from . import students

    if value in (None, ""):
        raise ValidationError({"effective_from": "Isi tanggal berlaku mulai."})
    try:
        return students.clean_date(value)
    except ValueError as error:
        raise ValidationError({"effective_from": str(error)})


def rule_set_rows(school, target, effective_from):
    return ConversionRule.objects.filter(
        school=school, scope=target["scope"], grade=target["grade"], program=target["program"],
        subject=target["subject"], effective_from=effective_from,
    )  # fmt: skip


def _snapshot(rows):
    return [{"kind": r.kind, "params": r.params} for r in rows]


@transaction.atomic
def save_rule_set(school, data, user):
    """Simpan satu rangkaian aturan (mengganti langkah-langkah rangkaian dengan cakupan + sasaran + tanggal yang sama),
    lalu hitung ulang nilai resmi. `original` (opsional) = kunci rangkaian lama bila cakupan / tanggal diubah.
    """
    target = clean_target(school, data)
    effective_from = _parse_date(data.get("effective_from"))
    steps = clean_steps(data.get("steps"))
    old_rows = []
    original = data.get("original")
    if isinstance(original, dict):
        old_target = clean_target(school, original)
        old_rows = list(rule_set_rows(school, old_target, _parse_date(original.get("effective_from"))))
    current = list(rule_set_rows(school, target, effective_from))
    before = _snapshot(old_rows or current)
    for row in {r.id: r for r in old_rows + current}.values():
        row.delete()
    for order, step in enumerate(steps):
        ConversionRule.objects.create(
            school=school, effective_from=effective_from, order=order, kind=step["kind"], params=step["params"],
            created_by=user, scope=target["scope"], grade=target["grade"], program=target["program"],
            subject=target["subject"],
        )  # fmt: skip
    label = f"{target_label(target)}, berlaku mulai {effective_from:%d-%m-%Y}"
    summary = recompute(school)
    AuditLog.objects.create(
        school=school, user=user, action="aturan_konversi", table="rpt_conversion_rule",
        old_value=before or None, new_value=steps,
        note=f"{'Ubah' if before else 'Tambah'} aturan konversi {label}: "
        + "; ".join(describe_step(s) for s in steps)
        + f". Nilai resmi dihitung ulang: {summary['updated']} berubah.",
    )  # fmt: skip
    return summary


@transaction.atomic
def delete_rule_set(school, data, user):
    target = clean_target(school, data)
    effective_from = _parse_date(data.get("effective_from"))
    rows = list(rule_set_rows(school, target, effective_from))
    if not rows:
        raise ValidationError({"detail": "Aturan tidak ditemukan."})
    before = _snapshot(rows)
    for row in rows:
        row.delete()
    summary = recompute(school)
    AuditLog.objects.create(
        school=school, user=user, action="aturan_konversi", table="rpt_conversion_rule", old_value=before,
        note=f"Hapus aturan konversi {target_label(target)}, berlaku mulai {effective_from:%d-%m-%Y}. "
        f"Nilai resmi dihitung ulang: {summary['updated']} berubah.",
    )  # fmt: skip
    return summary


def rule_sets(school):
    """Daftar rangkaian aturan untuk layar Pengaturan, urut cakupan umum -> khusus, tanggal terbaru dulu."""
    groups = {}
    rows = ConversionRule.objects.filter(school=school).select_related("program", "subject", "created_by")
    for rule in rows.order_by("order", "id"):
        groups.setdefault(set_key(rule), []).append(rule)
    result = []
    for rules in groups.values():
        first = rules[0]
        steps = [{"kind": r.kind, "params": r.params} for r in rules]
        result.append(
            {
                "key": "|".join(str(v or "") for v in set_key(first)),
                "scope": first.scope,
                "scope_label": first.get_scope_display(),
                "target_label": target_label(first),
                "grade": first.grade,
                "program": first.program_id,
                "subject": first.subject_id,
                "effective_from": first.effective_from,
                "steps": steps,
                "summary": [describe_step(s) for s in steps],
                "created_by": first.created_by.full_name if first.created_by else "",
                "created_at": first.created_at,
            }
        )
    rank = {scope: index for index, scope in enumerate(reversed(SCOPE_ORDER))}
    result.sort(key=lambda r: (rank[r["scope"]], r["target_label"], -r["effective_from"].toordinal()))
    return result


# --- Nilai resmi manual ---


@transaction.atomic
def set_manual(grade, value, reason, user):
    """Ubah nilai resmi satu nilai secara manual (Waka Kurikulum / admin). Alasan wajib. Dicatat di log rapor."""
    locks.ensure_editable(grade.class_group, grade.term)
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "Alasan wajib diisi untuk mengubah nilai resmi."})
    if len(reason) > 255:
        raise ValidationError({"reason": "Alasan maksimal 255 karakter."})
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 100:
        raise ValidationError({"official_score": "Nilai resmi harus bilangan bulat 0-100."})
    old = {"official_score": grade.official_score, "source": grade.official_source}
    grade.official_score, grade.official_source = value, OfficialSource.MANUAL
    grade.official_reason, grade.official_base_score = reason, grade.score
    grade.save(update_fields=["official_score", "official_source", "official_reason", "official_base_score"])
    AuditLog.objects.create(
        school=grade.school, user=user, action="nilai_resmi_manual", table="rpt_grade", record_id=grade.pk,
        class_group=grade.class_group, term=grade.term, old_value=old,
        new_value={"official_score": value, "source": OfficialSource.MANUAL, "pure_score": grade.score},
        note=f"{grade.student.full_name} - {grade.curriculum.subject.name}: nilai resmi "
        f"{old['official_score']} -> {value}. Alasan: {reason}",
    )  # fmt: skip
    return grade


@transaction.atomic
def clear_manual(grade, user, reason=""):
    """Kembalikan nilai resmi ke hasil aturan konversi."""
    locks.ensure_editable(grade.class_group, grade.term)
    if grade.official_source != OfficialSource.MANUAL:
        return grade
    old = {
        "official_score": grade.official_score,
        "source": OfficialSource.MANUAL,
        "reason": grade.official_reason,
    }
    grade.official_source, grade.official_reason, grade.official_base_score = OfficialSource.RULE, "", None
    grade.save(update_fields=["official_source", "official_reason", "official_base_score"])
    AuditLog.objects.create(
        school=grade.school, user=user, action="nilai_resmi_manual", table="rpt_grade", record_id=grade.pk,
        class_group=grade.class_group, term=grade.term, old_value=old,
        new_value={"official_score": grade.official_score, "source": OfficialSource.RULE},
        note=f"{grade.student.full_name} - {grade.curriculum.subject.name}: nilai resmi dikembalikan ke aturan "
        f"({old['official_score']} -> {grade.official_score})." + (f" Alasan: {reason.strip()}" if reason else ""),
    )  # fmt: skip
    return grade
