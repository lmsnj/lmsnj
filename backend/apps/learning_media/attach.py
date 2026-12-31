"""Pasang media ke kelas: membuat Materi jenis media di beberapa kelas-mapel guru sekaligus."""

from django.db import transaction
from django.db.models import Max
from rest_framework.exceptions import ValidationError

from apps.academics.selectors import team_assignments_for
from apps.materials.models import Material, MaterialType
from apps.materials.plan_excel import team_materials
from apps.materials.serializers import MaterialSerializer


def attach_targets(user, school, media):
    """Kelas-mapel guru di tahun ajaran terbarunya (satu baris per kelas-mapel, tim digabung) dan keadaan
    media ini di sana: `none` belum dipasang, `draft` materinya masih draf, `published` terlihat siswa."""
    assignments = list(
        team_assignments_for(user, school)
        .select_related("classroom", "subject")
        .order_by("classroom__name", "subject__name", "id")
    )
    latest = max((a.classroom.academic_year for a in assignments), default="")
    states = {}
    materials = Material.objects.filter(interactive_media=media).values_list(
        "teaching_assignment__classroom_id", "teaching_assignment__subject_id", "is_published"
    )
    for classroom_id, subject_id, is_published in materials:
        key = (classroom_id, subject_id)
        if is_published or key not in states:
            states[key] = "published" if is_published else "draft"
    rows = {}
    for assignment in assignments:
        if assignment.classroom.academic_year != latest:
            continue
        key = (assignment.classroom_id, assignment.subject_id)
        # Di tim, materi dicatat pada pengampu guru yang memasangnya.
        if key in rows and assignment.teacher_id != user.id:
            continue
        rows[key] = {
            "teaching_assignment": assignment.id,
            "classroom_name": assignment.classroom.name,
            "subject_name": assignment.subject.name,
            "state": states.get(key, "none"),
        }
    return list(rows.values())


def attach_media(request, school, media, title, assignment_ids):
    """Terbitkan media di kelas-mapel terpilih (semua atau tidak sama sekali). Materi yang sudah ada tetapi
    masih draf cukup diterbitkan; yang sudah terbit dilewati, jadi aman ditekan dua kali."""
    rows = {row["teaching_assignment"]: row for row in attach_targets(request.user, school, media)}
    if set(assignment_ids) - set(rows):
        raise ValidationError({"teaching_assignments": "Ada kelas yang bukan kelas Anda."})
    with transaction.atomic():
        for assignment_id in dict.fromkeys(assignment_ids):
            row = rows[assignment_id]
            if row["state"] == "published":
                continue
            assignment = team_assignments_for(request.user, school).get(pk=assignment_id)
            existing = team_materials(assignment)
            if row["state"] == "draft":
                material = existing.filter(interactive_media=media).order_by("order", "id").first()
                data = {"is_published": True}
            else:
                material = None
                data = {
                    "teaching_assignment": assignment_id,
                    "title": title,
                    "description": media.description,
                    "material_type": MaterialType.MEDIA,
                    "interactive_media": media.id,
                    "is_published": True,
                }
            serializer = MaterialSerializer(
                material, data=data, partial=material is not None, context={"request": request}
            )
            serializer.is_valid(raise_exception=True)
            if material is None:
                last = existing.aggregate(last=Max("order"))["last"] or 0
                serializer.save(created_by=request.user, order=last + 1)
            else:
                serializer.save()
    return attach_targets(request.user, school, media)
