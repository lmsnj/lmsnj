"""Kenaikan kelas di modul Rapor (Tahap 3 langkah 3c: RPT-D05 kenaikan, H07, H08).

- Kriteria (H07, Pengaturan > Data Sekolah): maks. jumlah mapel berpredikat terendah di rapor semester Genap, dan maks.
  hari tanpa keterangan dalam setahun (Ganjil + Genap). Kosong = kriteria itu tidak dipakai. Siswa yang tidak memenuhi
  disarankan "Ditinjau rapat"; keputusan akhir (Naik / Tidak Naik) tetap diisi manusia. Saran tidak disimpan.
- Proses (H08): siswa yang sudah diputuskan dimasukkan ke rombel tujuan di tahun ajaran berikutnya (anggota rombel
  rapor). Akun & kelas LMS TIDAK diubah (keputusan user 18 Des 2026): akun dipindah lewat menu Tahun Ajaran Baru LMS,
  yang bisa mengambil daftar "tinggal kelas" dari sini (`hold_back_users`), lalu "Ambil dari LMS" menyelaraskan rombel.
"""

from django.db import transaction
from django.db.models import Max
from rest_framework.exceptions import ValidationError

from . import grades, graduation
from .models import (
    AuditLog,
    ClassGroup,
    ClassMember,
    Graduation,
    GraduationStatus,
    Predicate,
    Promotion,
    PromotionStatus,
    ReportGrade,
    SchoolProfile,
    SemesterRecord,
)


def next_year(year):
    start = int(year[:4]) + 1
    return f"{start}/{start + 1}"


def criteria_of(school):
    profile = SchoolProfile.objects.filter(school=school).first()
    return {
        "max_low_subjects": profile.promotion_max_low_subjects if profile else None,
        "max_absent": profile.promotion_max_absent if profile else None,
    }


def suggestion(low_subjects, absent, criteria):
    """("naik" | "ditinjau", [alasan]) dari kriteria sekolah. Kriteria kosong dilewati."""
    reasons = []
    limit = criteria["max_low_subjects"]
    if limit is not None and low_subjects > limit:
        reasons.append(f"{low_subjects} mapel berpredikat terendah (maks. {limit})")
    limit = criteria["max_absent"]
    if limit is not None and absent > limit:
        reasons.append(f"{absent} hari tanpa keterangan (maks. {limit})")
    return ("ditinjau" if reasons else "naik"), reasons


def next_groups(class_group):
    return list(
        ClassGroup.objects.filter(
            school=class_group.school, academic_year=next_year(class_group.academic_year)
        ).order_by("grade", "name")
    )


def default_target(class_group, status, targets):
    """Rombel tujuan bawaan: tingkat berikutnya (naik) / tingkat sama (tidak naik), jurusan sama; nama rombel yang
    tingkatnya diganti diutamakan ("X-RPL" -> "XI-RPL"), selain itu satu-satunya kandidat."""
    levels = list(class_group.school.grades)
    index = levels.index(class_group.grade) + (1 if status == PromotionStatus.PROMOTED else 0)
    if status not in PromotionStatus.values or index >= len(levels):
        return None
    grade = levels[index]
    candidates = [g for g in targets if g.program_id == class_group.program_id and g.grade == grade]
    renamed = class_group.name.replace(class_group.grade, grade, 1)
    exact = [g for g in candidates if g.name == renamed]
    if exact:
        return exact[0]
    return candidates[0] if len(candidates) == 1 else None


def sheet(class_group):
    """Lembar kenaikan satu rombel: per siswa jumlah mapel berpredikat terendah (Genap), hari tanpa keterangan
    setahun, saran, keputusan, rombel tujuan, dan rombel yang sudah ia tempati di tahun ajaran berikutnya."""
    school = class_group.school
    members = grades.members_of(class_group, whole_year=True)
    ids = [m.student_id for m in members]
    predicates = list(Predicate.objects.filter(school=school).order_by("min_score"))
    lowest = predicates[0] if len(predicates) > 1 else None
    low = {}
    for grade in ReportGrade.objects.followed().filter(
        class_group=class_group, student_id__in=ids, term__semester=2, score__isnull=False
    ):
        if lowest and lowest.min_score <= grade.score <= lowest.max_score:
            low[grade.student_id] = low.get(grade.student_id, 0) + 1
    absent = {}
    for record in SemesterRecord.objects.filter(class_group=class_group, student_id__in=ids):
        absent[record.student_id] = absent.get(record.student_id, 0) + (record.absent or 0)
    decisions = {
        p.student_id: p for p in Promotion.objects.filter(class_group=class_group, student_id__in=ids)
    }
    targets = next_groups(class_group)
    placed = {
        m.student_id: m.class_group
        for m in ClassMember.objects.filter(class_group__in=targets, student_id__in=ids).select_related(
            "class_group"
        )
    }
    criteria = criteria_of(school)
    rows = []
    for member in members:
        sid = member.student_id
        advice, reasons = suggestion(low.get(sid, 0), absent.get(sid, 0), criteria)
        decision = decisions.get(sid)
        status = decision.status if decision else ""
        target = decision.target_group if decision and decision.target_group_id else None
        rows.append(
            {
                "id": sid,
                "number": member.number,
                "full_name": member.student.full_name,
                "nisn": member.student.nisn,
                "low_subjects": low.get(sid, 0),
                "absent": absent.get(sid, 0),
                "suggestion": advice,
                "reasons": reasons,
                "status": status,
                "note": decision.note if decision else "",
                "target_group": target.id if target else None,
                "suggested_target": getattr(
                    default_target(class_group, status or advice, targets), "id", None
                ),
                "placed_in": {"id": placed[sid].id, "name": placed[sid].name} if sid in placed else None,
            }
        )
    return {
        "criteria": criteria,
        "lowest_predicate": lowest.name if lowest else "",
        "next_year": next_year(class_group.academic_year),
        "targets": [{"id": g.id, "name": g.name, "grade": g.grade} for g in targets],
        "students": rows,
    }


def ensure_not_final(class_group):
    if graduation.is_final_grade(class_group):
        raise ValidationError(
            {"detail": "Rombel tingkat akhir memakai data Kelulusan, bukan kenaikan kelas."}
        )


@transaction.atomic
def save_records(class_group, records, user):
    """records: [{student, status?, target_group?, note?}] (semua atau tidak sama sekali)."""
    ensure_not_final(class_group)
    if not isinstance(records, list):
        raise ValidationError({"records": ["Format data tidak dikenal."]})
    members = {m.student_id: m.student for m in grades.members_of(class_group, whole_year=True)}
    targets = {g.id: g for g in next_groups(class_group)}
    existing = {p.student_id: p for p in Promotion.objects.filter(class_group=class_group)}
    errors, changed = [], []
    for raw in records:
        student = members.get(raw.get("student")) if isinstance(raw, dict) else None
        if student is None:
            errors.append("Ada siswa yang bukan anggota rombel ini.")
            continue
        record = existing.get(student.id) or Promotion(school=class_group.school, class_group=class_group,
                                                       student=student)  # fmt: skip
        before = (record.status, record.target_group_id, record.note)
        if "status" in raw:
            if (raw.get("status") or "") not in ("", *PromotionStatus.values):
                errors.append(f"{student.full_name}: keputusan tidak dikenal.")
                continue
            record.status = raw.get("status") or ""
        if "target_group" in raw:
            target = raw.get("target_group")
            if target in (None, ""):
                record.target_group = None
            elif target not in targets:
                errors.append(f"{student.full_name}: rombel tujuan harus di tahun ajaran "
                              f"{next_year(class_group.academic_year)}.")  # fmt: skip
                continue
            else:
                record.target_group = targets[target]
        if "note" in raw:
            note = str(raw.get("note") or "").strip()
            if len(note) > 255:
                errors.append(f"{student.full_name}: catatan maksimal 255 karakter.")
                continue
            record.note = note
        if (record.status, record.target_group_id, record.note) != before:
            changed.append(record)
    if errors:
        raise ValidationError({"records": sorted(set(errors), key=errors.index)})
    for record in changed:
        record.updated_by = user
        record.save()
    if changed:
        AuditLog.objects.create(school=class_group.school, user=user, action="kenaikan", table="rpt_promotion",
                                class_group=class_group, note=f"Keputusan kenaikan {len(changed)} siswa diubah.")  # fmt: skip
    return len(changed)


def apply_suggestions(class_group, user):
    """Siswa yang memenuhi kriteria & belum diputuskan -> Naik + rombel tujuan bawaan. Yang ditinjau rapat dibiarkan."""
    ensure_not_final(class_group)
    data = sheet(class_group)
    records = [
        {"student": row["id"], "status": PromotionStatus.PROMOTED,
         **({} if row["target_group"] else {"target_group": row["suggested_target"]})}
        for row in data["students"]
        if not row["status"] and row["suggestion"] == "naik"
    ]  # fmt: skip
    return save_records(class_group, records, user) if records else 0


def process(class_group, user, dry_run=True):
    """Masukkan siswa yang sudah diputuskan ke rombel tujuannya (anggota rombel rapor tahun berikutnya). Siswa yang
    sudah punya rombel di tahun itu, belum diputuskan, atau tanpa rombel tujuan dilewati. Tidak mengubah LMS.
    """
    ensure_not_final(class_group)
    data = sheet(class_group)
    targets = {t["id"]: t["name"] for t in data["targets"]}
    rows, adds = [], []
    for row in data["students"]:
        target = row["target_group"] or (row["suggested_target"] if row["status"] else None)
        if row["placed_in"]:
            result = f"sudah di {row['placed_in']['name']}"
        elif not row["status"]:
            result = "belum diputuskan"
        elif not target:
            result = "rombel tujuan belum dipilih"
        else:
            result = f"masuk {targets[target]}"
            adds.append((row["id"], target))
        rows.append({"id": row["id"], "full_name": row["full_name"], "status": row["status"], "result": result,
                     "added": not row["placed_in"] and bool(row["status"]) and bool(target)})  # fmt: skip
    if not dry_run and adds:
        with transaction.atomic():
            for student_id, target in adds:
                number = (
                    ClassMember.objects.filter(class_group_id=target).aggregate(n=Max("number"))["n"] or 0
                ) + 1
                ClassMember.objects.create(school=class_group.school, class_group_id=target, student_id=student_id,
                                           number=number)  # fmt: skip
                Promotion.objects.filter(
                    class_group=class_group, student_id=student_id, target_group__isnull=True
                ).update(target_group_id=target)
            AuditLog.objects.create(school=class_group.school, user=user, action="proses_kenaikan",
                                    table="rpt_class_member", class_group=class_group,
                                    note=f"{len(adds)} siswa dimasukkan ke rombel {data['next_year']}.")  # fmt: skip
    return {"dry_run": dry_run, "added": len(adds), "next_year": data["next_year"], "rows": rows}


def hold_back_users(school, year):
    """Akun LMS siswa yang TIDAK NAIK / TIDAK LULUS menurut rapor di tahun ajaran itu (untuk menu Tahun Ajaran Baru
    LMS, hanya dibaca). Siswa rapor tanpa akun LMS dihitung terpisah."""
    students = [
        p.student
        for p in Promotion.objects.filter(
            school=school, class_group__academic_year=year, status=PromotionStatus.HELD_BACK
        ).select_related("student")
    ]
    students += [
        g.student
        for g in Graduation.objects.filter(
            school=school, class_group__academic_year=year, status=GraduationStatus.FAILED
        ).select_related("student")
    ]
    linked = [s for s in students if s.user_id]
    return {
        "user_ids": [s.user_id for s in linked],
        "names": [s.full_name for s in linked],
        "unlinked": [s.full_name for s in students if not s.user_id],
    }
