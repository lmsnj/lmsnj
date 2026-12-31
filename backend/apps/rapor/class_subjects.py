"""Mapel yang tidak diikuti satu rombel (RPT-A11).

Struktur kurikulum berlaku per jurusan, padahal rombel paralel bisa berbeda (mis. TKJ 1 tanpa Digital Marketing, TKJ 2
tanpa Elektro). Pengecualian disimpan per rombel-semester; `grades.curricula_for` dan `ReportGrade.objects.followed()`
melewatinya, jadi mapel itu hilang dari nilai, leger, rapor, validasi, dan pemantauan rombel itu saja. Nilai yang sudah
ada TIDAK dihapus: hanya disembunyikan dan kembali tampil saat mapelnya diikutkan lagi.
"""

from django.db import transaction
from django.db.models import Count
from rest_framework.exceptions import ValidationError

from . import access, grades, locks
from .models import AcademicTerm, AuditLog, ClassSubjectExclusion, ReportGrade


def _graded(class_group, term):
    """{id mapel: jumlah siswa yang sudah punya nilai}, termasuk nilai yang sedang disembunyikan."""
    return dict(
        ReportGrade.objects.filter(class_group=class_group, term=term, score__isnull=False)
        .order_by()
        .values_list("curriculum__subject_id")
        .annotate(n=Count("id"))
    )


def _excluded(class_group, semester):
    return set(
        ClassSubjectExclusion.objects.filter(class_group=class_group, semester=semester).values_list(
            "subject_id", flat=True
        )
    )


def overview(class_group, term):
    graded, excluded = _graded(class_group, term), _excluded(class_group, term.semester)
    teachers = access.class_teachers([class_group.classroom_id])
    return {
        "class_group": {"id": class_group.id, "name": class_group.name},
        "term": {"id": term.id, "academic_year": term.academic_year, "semester": term.semester},
        "state": locks.state_of(class_group, term),
        "subjects": [
            {
                "id": c.subject_id,
                "name": c.subject.name,
                "code": c.leger_code or c.subject.code,
                "group": c.subject_group.name,
                "excluded": c.subject_id in excluded,
                "graded": graded.get(c.subject_id, 0),
                "teachers": [t.full_name for t in teachers.get((class_group.classroom_id, c.subject_id), [])],
            }
            for c in grades.curricula_for(class_group, term, include_excluded=True)
        ],
    }


@transaction.atomic
def save(class_group, term, excluded, user, confirm=False):
    """`excluded` = id semua mapel yang tidak diikuti rombel di semester ini. Perubahan yang sama diterapkan ke semester
    lain di tahun ajaran itu, kecuali rapornya terkunci atau mapelnya sudah bernilai di sana."""
    locks.ensure_editable(class_group, term)
    names = {
        c.subject_id: c.subject.name for c in grades.curricula_for(class_group, term, include_excluded=True)
    }
    if not isinstance(excluded, list) or not all(type(i) is int and i in names for i in excluded):
        raise ValidationError({"excluded": "Pilih mapel dari struktur kurikulum rombel ini."})
    before, wanted = _excluded(class_group, term.semester) & set(names), set(excluded)
    removed, restored = wanted - before, before - wanted
    if len(wanted) == len(names) and names:
        raise ValidationError({"excluded": "Minimal satu mapel harus tetap diikuti rombel ini."})
    graded = _graded(class_group, term)
    with_scores = [f"{names[i]} ({graded[i]} siswa)" for i in sorted(removed) if graded.get(i)]
    if with_scores and not confirm:
        raise ValidationError(
            {"confirm": f"Mapel ini sudah punya nilai: {', '.join(with_scores)}. Konfirmasi dulu."}
        )
    if not removed and not restored:
        return {"removed": 0, "restored": 0}

    _apply(class_group, term.semester, removed, restored, user)
    other_semester = 3 - term.semester
    other = AcademicTerm.objects.filter(
        school=class_group.school, academic_year=term.academic_year, semester=other_semester
    ).first()
    if other is None or locks.is_editable(class_group, other):
        other_graded = _graded(class_group, other) if other else {}
        _apply(class_group, other_semester, {i for i in removed if not other_graded.get(i)}, restored, user)

    parts = [("Dikeluarkan", removed), ("Diikutkan lagi", restored)]
    AuditLog.objects.create(
        school=class_group.school, user=user, action="mapel_rombel", table="rpt_class_subject_exclusion",
        class_group=class_group, term=term, old_value=sorted(before), new_value=sorted(wanted),
        note=". ".join(f"{label}: {', '.join(sorted(names[i] for i in ids))}" for label, ids in parts if ids),
    )  # fmt: skip
    return {"removed": len(removed), "restored": len(restored)}


def _apply(class_group, semester, removed, restored, user):
    rows = ClassSubjectExclusion.objects.filter(class_group=class_group, semester=semester)
    rows.filter(subject_id__in=restored).delete()
    existing = set(rows.values_list("subject_id", flat=True))
    ClassSubjectExclusion.objects.bulk_create(
        ClassSubjectExclusion(
            school=class_group.school,
            class_group=class_group,
            semester=semester,
            subject_id=i,
            created_by=user,
        )
        for i in sorted(removed - existing)
    )
