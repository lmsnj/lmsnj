"""Daftar rapor semester satu siswa untuk tombol "Rapor" di Buku Induk (RPT-B06): satu baris per semester yang sudah
punya nilai, di rombel tempat siswa itu tercatat (halaman cetak hanya memuat anggota rombel)."""

from django.db.models import Q

from . import access, grades, locks, services
from .models import ReportArchive, ReportGrade, ReportState


def build(student, user, school):
    """Terbaru dulu. `can_open` = boleh mencetak rapor rombel itu; aturannya sama dengan halaman cetak."""
    groups = list(student.memberships.values_list("class_group_id", flat=True))
    rows = (
        ReportGrade.objects.followed()
        .filter(student=student, class_group_id__in=groups)
        .filter(Q(score__isnull=False) | Q(official_score__isnull=False))
        .select_related("class_group__school", "term")
    )
    reports = {(g.class_group_id, g.term_id): (g.class_group, g.term) for g in rows}
    archived = set(
        ReportArchive.objects.filter(class_group_id__in=groups).values_list("class_group_id", "term_id")
    )
    states = locks.state_map(class_group_id__in=groups)
    result = []
    for key, (group, term) in reports.items():
        # siswa yang keluar sebelum semester itu berakhir tidak punya rapor semester itu (RPT-B04)
        if not grades.present_in(student, term):
            continue
        result.append(
            {"class_group": group.id, "class_group_name": group.name, "term": term.id,
             "academic_year": term.academic_year, "semester": term.semester,
             "semester_label": term.get_semester_display(),
             "semester_number": services.semester_number(group, term),
             "archived": key in archived, "state": states.get(key, ReportState.DRAFT),
             "can_open": access.can_view_class_group(user, school, group)}
        )  # fmt: skip
    return sorted(result, key=lambda r: (r["academic_year"], r["semester"]), reverse=True)
