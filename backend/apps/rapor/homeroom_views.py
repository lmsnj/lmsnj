"""API Data Wali Kelas (RPT-D01..D04): /api/rapor/homeroom/..."""

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.schools.context import require_school

from . import access, homeroom, locks, services
from .access import RaporAccess
from .grade_views import resolve_term
from .models import ClassGroup, Extracurricular


class HomeroomContext:
    def __init__(self, request, data, edit=False):
        self.school = require_school(request)
        self.group = get_object_or_404(
            ClassGroup.objects.select_related("program", "school"),
            school=self.school,
            pk=data.get("class_group"),
        )
        if not access.can_view_class_group(request.user, self.school, self.group):
            raise PermissionDenied("Data wali kelas hanya untuk wali kelas rombel ini dan pengelola rapor.")
        self.can_edit = access.can_edit_homeroom(request.user, self.group)
        if edit and not self.can_edit:
            raise PermissionDenied("Hanya wali kelas rombel ini yang dapat mengubah data wali kelas.")
        self.term = resolve_term(self.school, data.get("term"))
        if self.term.academic_year != self.group.academic_year:
            raise ValidationError({"term": "Semester harus pada tahun ajaran rombel ini."})


class HomeroomSheetView(APIView):
    """GET ?class_group=&term= : data wali kelas satu rombel. PUT {class_group, term, records}: simpan."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = HomeroomContext(request, request.query_params)
        state = locks.state_of(ctx.group, ctx.term)
        return Response(
            {
                "class_group": {"id": ctx.group.id, "name": ctx.group.name,
                                "has_classroom": ctx.group.classroom_id is not None},
                "term": {"id": ctx.term.id, "academic_year": ctx.term.academic_year, "semester": ctx.term.semester},
                "semester_number": services.semester_number(ctx.group, ctx.term),
                "state": state,
                "can_edit": ctx.can_edit and locks.is_editable(ctx.group, ctx.term),
                "note_limit": homeroom.note_limit(ctx.school),
                "extracurriculars": list(
                    Extracurricular.objects.filter(school=ctx.school, is_active=True).values("id", "name")
                ),
                "students": homeroom.sheet(ctx.group, ctx.term),
            }
        )  # fmt: skip

    def put(self, request):
        ctx = HomeroomContext(request, request.data, edit=True)
        records = request.data.get("records")
        if not isinstance(records, list):
            raise ValidationError({"records": "Kirim daftar data siswa."})
        return Response({"saved": homeroom.save_records(ctx.group, ctx.term, records, request.user)})


class HomeroomAttendanceView(APIView):
    """POST {class_group, term, reset?: [id siswa]}: tarik S/I/A (hari) dari presensi LMS."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = HomeroomContext(request, request.data, edit=True)
        reset = request.data.get("reset") or []
        if reset:
            homeroom.reset_attendance(ctx.group, ctx.term, reset)
        return Response(homeroom.pull_attendance(ctx.group, ctx.term, request.user))
