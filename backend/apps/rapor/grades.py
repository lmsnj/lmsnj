"""Nilai rapor semester (RPT-C01..C05).

- Tarik nilai (C01): nilai akhir = rumus bobot mapel di struktur kurikulum, dari nilai akhir asesmen LMS
  (`assessments.results.final_result`, sama dengan layar guru). Asesmen yang dihitung: terbit, di kelas LMS
  rombel & mapel itu, tenggatnya di dalam semester (Ganjil = Juli-Desember, Genap = Januari-Juni), dan
  judulnya memuat kata komponen. Komponen tanpa nilai dilewati dan bobotnya dibagi ulang. Hanya MEMBACA
  data asesmen.
- Nilai yang ditimpa guru (`is_overridden`) tidak ditimpa saat tarik ulang; nilai LMS tetap disimpan di
  `lms_score` agar bisa dibandingkan / dikembalikan.
- Deskripsi (C03): selama guru belum mengedit, deskripsi DIHITUNG saat dibaca dari bank deskripsi sesuai
  predikat nilai, jadi otomatis berubah jika rentang predikat atau bank diubah. Deskripsi yang diedit guru
  disimpan per siswa per mapel.
- Rata-rata (C05): rata-rata nilai mapel yang terisi (sel kosong tidak dihitung, seperti AVERAGE di Excel).
- Siswa mutasi keluar / keluar (RPT-B04) tidak dimuat di semester tempat ia keluar dan sesudahnya (`present_in`);
  semester sebelumnya tetap memuatnya (riwayat leger tidak hilang).
- Audit (RPT-G05): setelah rombel pernah diajukan, setiap perubahan nilai (manual, kembalikan ke LMS, tarik ulang,
  impor, PKL, remedial) dicatat di `rpt_grade_history`: siapa, kapan, nilai lama -> baru (`track_change`).
"""

import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import IntegerField, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.assessments.models import Assessment, Attempt, Question
from apps.assessments.results import final_result

from . import access, locks, services
from .models import (
    LEFT_STATUSES,
    AuditLog,
    ClassSubjectExclusion,
    Curriculum,
    DescriptionBank,
    GradeHistory,
    GradeSource,
    Predicate,
    ReportGrade,
    ReportStatus,
    SchoolProfile,
    TeacherScore,
)

# Alasan perubahan nilai di riwayat (RPT-G05). "remedial" dicatat sendiri oleh `_record_remedial`.
CHANGE_REASONS = {
    "manual": "Diubah manual",
    "reset": "Dikembalikan ke nilai LMS",
    "lms": "Tarik ulang dari LMS",
    "import": "Impor Excel",
    "form": "Form Nilai Guru",
    "pkl": "Rata-rata PKL",
    "remedial": "Remedial LMS",
}


def was_submitted(class_group, term):
    """True jika rapor rombel-semester ini pernah diajukan (tetap True setelah dikembalikan / dibuka kunci)."""
    return ReportStatus.objects.filter(
        class_group=class_group, term=term, submitted_at__isnull=False
    ).exists()


def track_change(grade, old, reason, user, audited):
    """Catat perubahan nilai `grade` (sudah disimpan) jika rombel pernah diajukan dan nilainya benar berubah."""
    if not audited or old == grade.score:
        return
    GradeHistory.objects.create(
        school=grade.school, grade=grade, old_score=old, new_score=grade.score, reason=reason,
        note=CHANGE_REASONS.get(reason, ""), changed_by=user,
    )  # fmt: skip


def round_score(value):
    """Pembulatan rapor: setengah ke atas (84,5 -> 85), bukan pembulatan bankir bawaan Python."""
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def average(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return float((Decimal(sum(values)) / len(values)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def exact_average(values):
    """Rata-rata tanpa pembulatan, seperti AVERAGE Excel (sel kosong diabaikan)."""
    filled = [v for v in values if v is not None]
    return sum(filled) / len(filled) if filled else None


def predicate_for_average(predicates, value):
    """Predikat untuk rata-rata berdesimal. Rentang predikat ditulis bilangan bulat (80-100, 50-79, ...);
    leger lama memakai rumus ">79" / ">49", jadi 79,5 masuk predikat di atasnya. `predicates` urut min turun.
    """
    if value is None:
        return None
    return next((p for p in predicates if value > p.min_score - 1), None)


def term_window(term):
    tz = timezone.get_current_timezone()
    if term.semester == 1:
        start, end = datetime(term.start_year, 7, 1), datetime(term.start_year + 1, 1, 1)
    else:
        start, end = datetime(term.start_year + 1, 1, 1), datetime(term.start_year + 1, 7, 1)
    return timezone.make_aware(start, tz), timezone.make_aware(end, tz)


def curricula_for(class_group, term, include_excluded=False):
    """Struktur tahun ajaran semester itu. Rombel arsip rapor lama hanya memakai mapel yang bernilai di rombelnya, karena
    mapel pilihan rombel paralel (mis. DKV 1 & DKV 2) bisa berbeda. Mapel yang tidak diikuti rombel ini dilewati (RPT-A11, `class_subjects.py`)."""
    queryset = Curriculum.objects.filter(
        program=class_group.program,
        semester_number=services.semester_number(class_group, term),
        academic_year=term.academic_year,
    )
    if not include_excluded:
        excluded = ClassSubjectExclusion.objects.filter(class_group=class_group, semester=term.semester)
        queryset = queryset.exclude(subject_id__in=excluded.values("subject_id"))
    if services.archive_of(class_group, term):
        queryset = queryset.filter(
            pk__in=ReportGrade.objects.filter(class_group=class_group, term=term).values("curriculum_id")
        )
    return list(
        queryset.select_related("subject", "subject_group", "teacher").order_by(
            "subject_group__order", "subject_group_id", "order", "id"
        )
    )


def enrolled_until(student, end):
    """False jika siswa mutasi keluar / keluar sebelum tanggal `end` (eksklusif). Tanggal keluar kosong = hari ini,
    jadi siswa yang baru ditandai keluar hilang dari semester berjalan tetapi tetap ada di semester yang sudah lewat.
    """
    if student.status not in LEFT_STATUSES:
        return True
    return (student.left_date or timezone.localdate()) >= end


def present_in(student, term):
    return enrolled_until(student, term_window(term)[1].date())


def members_of(class_group, term=None, whole_year=False):
    """Anggota rombel. Dengan `term`: hanya yang masih bersekolah sampai akhir semester itu; `whole_year`: sampai
    akhir tahun ajaran (kenaikan & kelulusan). Tanpa keduanya: semua anggota (RPT-B04)."""
    members = class_group.members.select_related("student").order_by("number", "student__full_name")
    if whole_year:
        end = date(int(class_group.academic_year[:4]) + 1, 7, 1)
        return [m for m in members if enrolled_until(m.student, end)]
    return [m for m in members if term is None or present_in(m.student, term)]


def weighted_score(components):
    """components: [(bobot, nilai atau None)] -> nilai akhir bulat, None jika tidak ada nilai sama sekali."""
    present = [(w, s) for w, s in components if s is not None]
    total = sum(w for w, _ in present)
    if not total:
        return None
    return round_score(sum(Decimal(str(w)) * Decimal(str(s)) for w, s in present) / total)


def remedial_score(first, final, cap):
    """Nilai rapor dari hasil LMS (RPT-H06). `first` = nilai sebelum remedial (pengerjaan pertama), `final` = nilai
    akhir LMS setelah remedial. Hasil remedial dibatasi `cap` (batas sekolah, kosong = tanpa batas), tetapi nilai
    tidak pernah turun di bawah nilai sebelum remedial."""
    if final is None or cap is None or first is None or final <= first:
        return final
    return max(first, min(final, cap))


def counted_assessments(class_group, term, curriculum):
    """Asesmen LMS yang dihitung untuk satu mapel (terbit, kelas & mapel rombel, tenggat di dalam semester) +
    pengerjaannya {(id asesmen, id akun siswa): [Attempt]}."""
    start, end = term_window(term)
    points = (
        Question.objects.filter(assessment=OuterRef("pk"))
        .order_by()
        .values("assessment")
        .annotate(total=Sum("points"))
        .values("total")[:1]
    )
    assessments = list(
        Assessment.objects.filter(
            teaching_assignment__classroom_id=class_group.classroom_id,
            teaching_assignment__subject_id=curriculum.subject_id,
            is_published=True,
            due_at__gte=start,
            due_at__lt=end,
        )
        .annotate(max_score=Coalesce(Subquery(points, output_field=IntegerField()), 0))
        .order_by("due_at", "id")
    )
    attempts = {}
    for attempt in Attempt.objects.filter(assessment__in=assessments).order_by("number"):
        attempts.setdefault((attempt.assessment_id, attempt.student_id), []).append(attempt)
    return assessments, attempts


def lms_details(class_group, term, curriculum):
    """{id akun siswa: {"first", "final", "items"}}: nilai mapel menurut rumus bobot dari pengerjaan pertama
    (sebelum remedial) dan dari nilai akhir LMS, plus hasil tiap asesmen yang dihitung."""
    assessments, attempts = counted_assessments(class_group, term, curriculum)
    words = [(c["weight"], c["title_contains"].lower()) for c in curriculum.weights]
    details = {}
    for student_id in {student_id for _, student_id in attempts}:
        results = {
            a.id: final_result(a, attempts.get((a.id, student_id), []), a.max_score)
            for a in assessments
            if any(word in a.title.lower() for _, word in words)
        }
        first, final = [], []
        for weight, word in words:
            matched = [results[a.id] for a in assessments if a.id in results and word in a.title.lower()]
            for target, key in ((first, "first_score"), (final, "final_score")):
                values = [r[key] for r in matched if r[key] is not None]
                target.append((weight, sum(values) / len(values) if values else None))
        details[student_id] = {
            "first": weighted_score(first),
            "final": weighted_score(final),
            "items": [
                {"assessment": a.id, "title": a.title, "status": results[a.id]["status"],
                 "first_score": results[a.id]["first_score"], "final_score": results[a.id]["final_score"],
                 "remedial_used": results[a.id]["remedial_used"], "remedial_left": results[a.id]["remedial_left"],
                 "remedial_due_at": results[a.id]["remedial_due_at"], "passing_score": a.passing_score}
                for a in assessments
                if a.id in results and attempts.get((a.id, student_id))
            ],
        }  # fmt: skip
    return details


def _is_sas_title(title, curriculum):
    """Asesmen SAS menurut komponen SAS di rumus bobot mapel; tanpa rumus = judulnya memuat kata "SAS"."""
    parts = curriculum.weights or []
    named = [p for p in parts if re.search(r"\bsas\b", f"{p['label']} {p['title_contains']}", re.I)]
    words = [p["title_contains"].lower() for p in (named or (parts if len(parts) == 1 else []))]
    if words:
        return any(word in title.lower() for word in words)
    return bool(re.search(r"\bsas\b|sumatif akhir semester", title, re.I))


def sas_scores(class_group, term, curriculum):
    """{id akun siswa: (SAS asli, SAS setelah remedial atau None)} langsung dari asesmen LMS, tanpa menyimpan apa pun.
    Asli = pengerjaan pertama. Siswa yang belum ujian atau esainya belum dinilai tidak dimuat."""
    if class_group.classroom_id is None:
        return {}
    assessments, attempts = counted_assessments(class_group, term, curriculum)
    exams = [a for a in assessments if _is_sas_title(a.title, curriculum)]
    cap = remedial_cap(class_group.school)
    scores = {}
    for student_id in {student for _, student in attempts}:
        results = [final_result(a, attempts.get((a.id, student_id), []), a.max_score) for a in exams]
        results = [r for r in results if r["first_score"] is not None]
        if not results:
            continue
        first = round_score(sum(r["first_score"] for r in results) / len(results))
        final = round_score(sum(r["final_score"] for r in results) / len(results))
        final = remedial_score(first, final, cap)
        scores[student_id] = (first, final if final > first else None)
    return scores


def remedial_cap(school):
    profile = SchoolProfile.objects.filter(school=school).first()
    return profile.remedial_max_score if profile else None


@transaction.atomic
def pull_lms(class_group, term, curricula, user):
    """Tarik nilai untuk mapel `curricula` (yang punya rumus bobot). Mengembalikan ringkasan.

    Siswa yang ikut remedial di LMS: nilai = `remedial_score` (dibatasi batas sekolah); nilai lama dicatat di
    riwayat nilai (`rpt_grade_history`, alasan "remedial") dan log rapor."""
    locks.ensure_editable(class_group, term)
    if class_group.classroom_id is None:
        raise ValidationError({"detail": "Rombel ini belum dihubungkan ke kelas LMS (Pengaturan > Rombel)."})
    members = members_of(class_group, term)
    cap = remedial_cap(class_group.school)
    summary = {"curricula": 0, "updated": 0, "kept_overridden": 0, "no_data": 0, "without_account": 0,
               "remedial": 0}  # fmt: skip
    summary["without_account"] = sum(1 for m in members if m.student.user_id is None)
    audited = was_submitted(class_group, term)
    for curriculum in curricula:
        if not curriculum.weights:
            continue
        summary["curricula"] += 1
        details = lms_details(class_group, term, curriculum)
        for member in members:
            student = member.student
            detail = details.get(student.user_id) if student.user_id else None
            score = remedial_score(detail["first"], detail["final"], cap) if detail else None
            if score is None:
                summary["no_data"] += 1
                continue
            grade, _ = ReportGrade.objects.get_or_create(
                student=student,
                curriculum=curriculum,
                term=term,
                defaults={
                    "school": class_group.school,
                    "class_group": class_group,
                    "source": GradeSource.LMS,
                },
            )
            old = grade.score
            remedied = False
            grade.lms_score = score
            grade.class_group = class_group
            if grade.is_overridden:
                summary["kept_overridden"] += 1
            else:
                grade.score = score
                grade.source = GradeSource.LMS
                summary["updated"] += 1
                remedied = detail["first"] is not None and score > detail["first"]
                if remedied and old != score:
                    _record_remedial(grade, old if old is not None else detail["first"], score, cap, user)
                    summary["remedial"] += 1
            grade.updated_by = user
            grade.save()
            if not remedied:
                track_change(grade, old, "lms", user, audited)
    return summary


def _record_remedial(grade, old, new, cap, user):
    note = f"Remedial LMS (batas {cap})" if cap is not None else "Remedial LMS"
    GradeHistory.objects.create(
        school=grade.school,
        grade=grade,
        old_score=old,
        new_score=new,
        reason="remedial",
        note=note,
        changed_by=user,
    )
    AuditLog.objects.create(
        school=grade.school, user=user, action="remedial", table="rpt_grade", record_id=grade.pk,
        class_group=grade.class_group, term=grade.term, old_value={"score": old}, new_value={"score": new}, note=note,
    )  # fmt: skip


def description_lookup(class_group, term):
    """{(id kurikulum, id predikat): teks} + daftar predikat sekolah (diambil sekali)."""
    predicates = list(Predicate.objects.filter(school=class_group.school).order_by("-min_score"))
    bank = DescriptionBank.objects.filter(
        program=class_group.program,
        semester_number=services.semester_number(class_group, term),
        academic_year=term.academic_year,
    )
    return {(d.curriculum_id, d.predicate_id): d.text for d in bank}, predicates


def describe(grade_score, curriculum_id, texts, predicates):
    predicate = services.predicate_for(predicates, grade_score)
    if predicate is None:
        return None, ""
    return predicate, texts.get((curriculum_id, predicate.id), "")


def official_description(official, pure_predicate, pure_description, curriculum_id, texts, predicates):
    """Predikat & deskripsi versi resmi (RPT-I02): predikat dari nilai resmi. Jika predikatnya sama dengan versi murni,
    deskripsi versi murni dipakai (termasuk editan guru); jika berbeda, deskripsi otomatis bank sesuai predikat resmi.
    """
    predicate, auto = describe(official, curriculum_id, texts, predicates)
    if predicate is not None and pure_predicate is not None and predicate.id == pure_predicate.id:
        return predicate, pure_description
    return predicate, auto


def sheet(class_group, term, curricula, version="murni"):
    """Data layar nilai / leger satu rombel. `version` = "murni" (bawaan, nilai asli) atau "resmi" (nilai rapor
    resmi untuk dinas, RPT-I02): menentukan isi score/predicate/description/average. Setiap sel juga selalu membawa
    kedua versi (`pure_*`, `official_*`) untuk tampilan berdampingan."""
    members = members_of(class_group, term)
    grades = {
        (g.student_id, g.curriculum_id): g
        for g in ReportGrade.objects.filter(
            term=term, student__in=[m.student for m in members], curriculum__in=curricula
        ).prefetch_related("teacher_scores__teacher")
    }
    texts, predicates = description_lookup(class_group, term)
    official_version = version == "resmi"
    students = []
    for member in members:
        cells = {}
        for curriculum in curricula:
            grade = grades.get((member.student_id, curriculum.id))
            score = grade.score if grade else None
            predicate, auto = describe(score, curriculum.id, texts, predicates)
            description = grade.description if grade and grade.description_edited else auto
            official = grade.official_score if grade else None
            off_predicate, off_description = official_description(
                official, predicate, description, curriculum.id, texts, predicates
            )
            shown = off_predicate if official_version else predicate
            cells[str(curriculum.id)] = {
                "score": official if official_version else score,
                "lms_score": grade.lms_score if grade else None,
                "source": grade.source if grade else None,
                "is_overridden": bool(grade and grade.is_overridden),
                # rincian per guru hanya berlaku selama nilainya memang berasal dari form
                "teacher_scores": (
                    [{"teacher": t.teacher.full_name, "score": t.score} for t in grade.teacher_scores.all()]
                    if grade and grade.source == GradeSource.FORM
                    else []
                ),
                "predicate": shown.name if shown else "",
                "description": off_description if official_version else description,
                "description_edited": bool(grade and grade.description_edited),
                # kedua versi (RPT-I03 leger berdampingan)
                "pure_score": score,
                "official_score": official,
                "official_predicate": off_predicate.name if off_predicate else "",
                "official_description": off_description,
                "official_source": grade.official_source if grade else "rule",
                "official_reason": grade.official_reason if grade else "",
                "official_stale": bool(grade and grade.official_stale),
            }
        students.append(
            {
                "id": member.student_id,
                "number": member.number,
                "full_name": member.student.full_name,
                "nis": member.student.nis,
                "nisn": member.student.nisn,
                "has_account": member.student.user_id is not None,
                "cells": cells,
                "average": average([c["score"] for c in cells.values()]),
            }
        )
    return students, predicates


def combined_score(scores):
    """Nilai rapor dari nilai beberapa guru: rata-rata yang mengisi (satu guru = nilainya sendiri)."""
    return round_score(Decimal(sum(scores)) / len(scores))


def _form_score(grade, score, user):
    """Simpan nilai form milik `user`, kembalikan nilai rapornya. Unggahan admin = nilai akhir langsung."""
    if access.is_operator(user):
        grade.teacher_scores.all().delete()
        return score
    TeacherScore.objects.update_or_create(
        grade=grade, teacher=user, defaults={"school_id": grade.school_id, "score": score}
    )
    return combined_score(list(grade.teacher_scores.values_list("score", flat=True)))


def save_records(class_group, term, curricula_by_id, records, user):
    """records: [{student, curriculum, score?, description?, reset?}] (semua atau tidak sama sekali).

    - score: bilangan bulat 0-100 atau null (kosongkan). Berbeda dari nilai LMS = ditandai diubah manual.
    - description: teks = disimpan sebagai editan guru; null/"" = kembali ke deskripsi otomatis.
    - reset: true = kembalikan nilai ke hasil tarik LMS terakhir.
    - source "form": score = nilai dari guru ini; yang disimpan = rata-rata semua guru yang mengisi (RPT-C09).
      Mengosongkan nilai atau reset ikut menghapus nilai per guru; nilai yang diketik di tabel = nilai akhir.
    """
    locks.ensure_editable(class_group, term)
    member_ids = {m.student_id for m in members_of(class_group, term)}
    errors = []
    cleaned = []
    for index, record in enumerate(records):
        student_id, curriculum_id = record.get("student"), record.get("curriculum")
        if student_id not in member_ids:
            errors.append(f"Baris {index + 1}: siswa bukan anggota rombel ini.")
            continue
        curriculum = curricula_by_id.get(curriculum_id)
        if curriculum is None:
            errors.append(
                f"Baris {index + 1}: mapel tidak ada di struktur kurikulum rombel ini / bukan mapel Anda."
            )
            continue
        if "score" in record and record["score"] not in (None, ""):
            score = record["score"]
            if isinstance(score, str) and score.strip().isdigit():
                score = int(score.strip())
            if not isinstance(score, int) or isinstance(score, bool) or not 0 <= score <= 100:
                errors.append(f"Baris {index + 1}: nilai harus bilangan bulat 0-100.")
                continue
            record = {**record, "score": score}
        cleaned.append((student_id, curriculum, record))
    if errors:
        raise ValidationError({"records": errors})
    audited = was_submitted(class_group, term)
    with transaction.atomic():
        for student_id, curriculum, record in cleaned:
            grade, _ = ReportGrade.objects.get_or_create(
                student_id=student_id,
                curriculum=curriculum,
                term=term,
                defaults={"school": class_group.school, "class_group": class_group},
            )
            old = grade.score
            if record.get("reset") or ("score" in record and record["score"] in (None, "")):
                grade.teacher_scores.all().delete()
            if record.get("reset"):
                grade.score = grade.lms_score
                grade.is_overridden = False
                grade.source = GradeSource.LMS if grade.lms_score is not None else GradeSource.MANUAL
            elif "score" in record:
                score = record["score"] if record["score"] not in ("",) else None
                grade.score = score
                if record.get("source") == GradeSource.FORM:
                    # nilai olahan guru: tarik ulang dari LMS tidak boleh menimpanya, walau angkanya kebetulan sama
                    grade.is_overridden, grade.source = True, GradeSource.FORM
                    grade.score = _form_score(grade, score, user)
                elif grade.lms_score is not None and score == grade.lms_score:
                    grade.is_overridden, grade.source = False, GradeSource.LMS
                else:
                    grade.is_overridden = grade.lms_score is not None
                    grade.source = record.get("source") or GradeSource.MANUAL
            if "description" in record:
                text = (record["description"] or "").strip()
                grade.description, grade.description_edited = text, bool(text)
            grade.class_group = class_group
            grade.updated_by = user
            grade.save()
            reason = "reset" if record.get("reset") else record.get("source") or GradeSource.MANUAL
            track_change(grade, old, reason, user, audited)
    return len(cleaned)
