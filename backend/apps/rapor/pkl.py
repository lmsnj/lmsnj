"""Praktik Kerja Lapangan (RPT-E01..E03): penempatan, nilai per tujuan pembelajaran (TP), rata-rata, S/I/A, catatan.

- TP & deskripsinya per program keahlian (sheet CAPAIAN PKL); jumlah TP dinamis.
- Deskripsi nilai TP otomatis dari predikat nilai (dibaca saat tampil, ikut perubahan rentang predikat) kecuali
  diedit; teks editan disimpan per siswa per TP.
- Rata-rata = rata-rata nilai TP yang terisi (seperti AVERAGE Excel); ditampilkan 2 desimal.
- Rata-rata PKL bisa disalin ke nilai rapor mapel PKL (sumber "pkl"); nilai mapel yang sudah diisi dari sumber lain
  tidak ditimpa.
- Penyimpanan memakai kunci rapor rombel-semester (`locks.ensure_editable`), sama dengan nilai & data wali kelas.
"""

from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Role, User

from . import grades, locks, services, students
from .models import GradeSource, PklDescription, PklGrade, PklObjective, PklPlacement, Predicate, ReportGrade

TEXT_FIELDS = {"place": ("Tempat PKL", 150), "instructor": ("Instruktur DUDI", 150),
               "mentor_name": ("Guru pembimbing", 150)}  # fmt: skip
NOTE_LIMIT = 1000


def objectives_for(program):
    return list(PklObjective.objects.filter(program=program).order_by("order", "id"))


def predicates_of(school):
    return list(Predicate.objects.filter(school=school).order_by("-min_score"))


def description_lookup(objectives):
    return {
        (d.objective_id, d.predicate_id): d.text
        for d in PklDescription.objects.filter(objective__in=objectives)
    }


def mentor_label(placement):
    if placement is None:
        return ""
    return placement.mentor.full_name if placement.mentor_id else placement.mentor_name


def sheet(class_group, term, only_mentor=None):
    """Baris PKL anggota rombel. `only_mentor` = hanya siswa bimbingan guru itu."""
    objectives = objectives_for(class_group.program)
    predicates = predicates_of(class_group.school)
    texts = description_lookup(objectives)
    members = grades.members_of(class_group, term)
    placements = {
        p.student_id: p
        for p in PklPlacement.objects.filter(
            term=term, student__in=[m.student for m in members]
        ).select_related("mentor")
    }
    scores = {}
    for grade in PklGrade.objects.filter(placement__in=placements.values()):
        scores[(grade.placement_id, grade.objective_id)] = grade
    rows = []
    for member in members:
        placement = placements.get(member.student_id)
        if only_mentor is not None and (placement is None or placement.mentor_id != only_mentor.id):
            continue
        cells = {}
        for objective in objectives:
            grade = scores.get((placement.id, objective.id)) if placement else None
            score = grade.score if grade else None
            predicate = services.predicate_for(predicates, score)
            auto = texts.get((objective.id, predicate.id), "") if predicate else ""
            edited = bool(grade and grade.description_edited)
            cells[str(objective.id)] = {
                "score": score,
                "predicate": predicate.name if predicate else "",
                "description": grade.description if edited else auto,
                "description_edited": edited,
            }
        values = [c["score"] for c in cells.values()]
        rows.append(
            {
                "id": member.student_id,
                "number": member.number,
                "full_name": member.student.full_name,
                "nis": member.student.nis,
                "nisn": member.student.nisn,
                "place": placement.place if placement else "",
                "starts_on": placement.starts_on if placement else None,
                "ends_on": placement.ends_on if placement else None,
                "instructor": placement.instructor if placement else "",
                "mentor": placement.mentor_id if placement else None,
                "mentor_name": mentor_label(placement),
                "sick": placement.sick if placement else None,
                "permit": placement.permit if placement else None,
                "absent": placement.absent if placement else None,
                "note": placement.note if placement else "",
                "cells": cells,
                "average": grades.average(values),
                "exact_average": grades.exact_average(values),
            }
        )
    return objectives, predicates, rows


def _days(value, label, number):
    if value in (None, ""):
        return None
    if isinstance(value, bool) or not str(value).isdigit() or int(value) > 200:
        raise ValidationError({"records": [f"Baris {number}: {label} diisi jumlah hari 0-200."]})
    return int(value)


def _score(value, number):
    if value in (None, ""):
        return None
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 100:
        raise ValidationError({"records": [f"Baris {number}: nilai TP harus bilangan bulat 0-100."]})
    return value


def _date(value, label, number):
    if value in (None, ""):
        return None
    try:
        return students.clean_date(value)
    except ValueError as error:
        raise ValidationError({"records": [f"Baris {number}: {label}: {error}"]})


@transaction.atomic
def save_records(class_group, term, records, user, mentor_only=False):
    """records: [{student, place?, starts_on?, ends_on?, instructor?, mentor?, mentor_name?, sick?, permit?, absent?,
    note?, scores?: {id TP: nilai}, descriptions?: {id TP: teks}}] (semua atau tidak sama sekali).
    mentor_only = guru pembimbing: hanya siswa bimbingannya, tanpa mengubah penempatan & pembimbing."""
    locks.ensure_editable(class_group, term)
    school = class_group.school
    members = {m.student_id for m in grades.members_of(class_group, term)}
    objectives = {o.id: o for o in objectives_for(class_group.program)}
    saved = 0
    for number, item in enumerate(records, start=1):
        student_id = item.get("student")
        if student_id not in members:
            raise ValidationError({"records": [f"Baris {number}: siswa bukan anggota rombel ini."]})
        placement = PklPlacement.objects.filter(student_id=student_id, term=term).first()
        if mentor_only:
            if placement is None or placement.mentor_id != user.id:
                raise ValidationError({"records": [f"Baris {number}: siswa ini bukan bimbingan Anda."]})
            item = {k: v for k, v in item.items() if k in ("student", "sick", "permit", "absent", "note", "scores",
                                                         "descriptions")}  # fmt: skip
        if placement is None:
            placement = PklPlacement(school=school, student_id=student_id, term=term)
        placement.class_group = class_group
        for field, (label, limit) in TEXT_FIELDS.items():
            if field in item:
                value = (item[field] or "").strip()
                if len(value) > limit:
                    raise ValidationError(
                        {"records": [f"Baris {number}: {label} maksimal {limit} karakter."]}
                    )
                setattr(placement, field, value)
        for field, label in (("starts_on", "Tanggal mulai"), ("ends_on", "Tanggal selesai")):
            if field in item:
                setattr(placement, field, _date(item[field], label, number))
        if placement.starts_on and placement.ends_on and placement.ends_on < placement.starts_on:
            raise ValidationError({"records": [f"Baris {number}: tanggal selesai sebelum tanggal mulai."]})
        if "mentor" in item:
            mentor_id = item["mentor"] or None
            if (
                mentor_id
                and not User.objects.filter(pk=mentor_id, role=Role.TEACHER, schools=school).exists()
            ):
                raise ValidationError(
                    {"records": [f"Baris {number}: guru pembimbing harus guru sekolah ini."]}
                )
            placement.mentor_id = mentor_id
        for field, label in (("sick", "Sakit"), ("permit", "Izin"), ("absent", "Tanpa keterangan")):
            if field in item:
                setattr(placement, field, _days(item[field], label, number))
        if "note" in item:
            note = (item["note"] or "").strip()
            if len(note) > NOTE_LIMIT:
                raise ValidationError(
                    {"records": [f"Baris {number}: catatan maksimal {NOTE_LIMIT} karakter."]}
                )
            placement.note = note
        placement.updated_by = user
        placement.save()
        scores = item.get("scores") or {}
        descriptions = item.get("descriptions") or {}
        for key in set(scores) | set(descriptions):
            objective = objectives.get(int(key)) if str(key).isdigit() else None
            if objective is None:
                raise ValidationError({"records": [f"Baris {number}: tujuan pembelajaran tidak dikenal."]})
            grade, _ = PklGrade.objects.get_or_create(
                placement=placement, objective=objective, defaults={"school": school}
            )
            if key in scores:
                grade.score = _score(scores[key], number)
            if key in descriptions:
                text = (descriptions[key] or "").strip()
                grade.description, grade.description_edited = text, bool(text)
            grade.save()
        saved += 1
    return saved


@transaction.atomic
def copy_to_report(class_group, term, curriculum, user):
    """Salin rata-rata PKL (dibulatkan) ke nilai rapor mapel PKL. Nilai mapel dari sumber lain tidak ditimpa."""
    locks.ensure_editable(class_group, term)
    _, _, rows = sheet(class_group, term)
    summary = {"copied": 0, "unchanged": 0, "kept": 0, "empty": 0}
    audited = grades.was_submitted(class_group, term)
    for row in rows:
        if row["exact_average"] is None:
            summary["empty"] += 1
            continue
        score = grades.round_score(row["exact_average"])
        grade = ReportGrade.objects.filter(student_id=row["id"], curriculum=curriculum, term=term).first()
        if grade is None:
            created = ReportGrade.objects.create(
                school=class_group.school, student_id=row["id"], curriculum=curriculum, term=term,
                class_group=class_group, score=score, source=GradeSource.PKL, updated_by=user,
            )  # fmt: skip
            grades.track_change(created, None, "pkl", user, audited)
            summary["copied"] += 1
        elif grade.source != GradeSource.PKL and grade.score is not None:
            summary["kept"] += 1
        elif grade.score == score:
            summary["unchanged"] += 1
        else:
            old = grade.score
            grade.score, grade.source, grade.is_overridden = score, GradeSource.PKL, False
            grade.class_group, grade.updated_by = class_group, user
            grade.save()
            grades.track_change(grade, old, "pkl", user, audited)
            summary["copied"] += 1
    return summary


# --- Tujuan pembelajaran (pengaturan) ---


def objective_data(objective, predicates, texts):
    return {
        "id": objective.id,
        "program": objective.program_id,
        "order": objective.order,
        "statement": objective.statement,
        "descriptions": {str(p.id): texts.get((objective.id, p.id), "") for p in predicates},
    }


@transaction.atomic
def save_objective(school, program, data, objective=None):
    statement = str(data.get("statement") or "").strip()
    if not statement:
        raise ValidationError({"statement": "Rumusan tujuan pembelajaran wajib diisi."})
    if objective is None:
        last = PklObjective.objects.filter(program=program).order_by("-order").first()
        objective = PklObjective(school=school, program=program, order=(last.order + 1) if last else 1)
    if "order" in data and str(data["order"]).isdigit():
        objective.order = int(data["order"])
    objective.statement = statement
    objective.save()
    predicates = {str(p.id): p for p in predicates_of(school)}
    for key, text in (data.get("descriptions") or {}).items():
        predicate = predicates.get(str(key))
        if predicate is None:
            raise ValidationError({"descriptions": "Predikat tidak dikenal."})
        text = str(text or "").strip()
        if text:
            PklDescription.objects.update_or_create(
                objective=objective, predicate=predicate, defaults={"school": school, "text": text}
            )
        else:
            PklDescription.objects.filter(objective=objective, predicate=predicate).delete()
    return objective
