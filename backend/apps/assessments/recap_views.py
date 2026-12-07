"""Rekap nilai asesmen: per kelas (admin & wali kelas) dan satu asesmen lintas kelas (admin). Lihat recap.py."""

import re

from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import Classroom
from apps.accounts.models import Role
from apps.accounts.permissions import IsAdmin, IsAdminOrTeacher
from apps.common.excel import template_response
from apps.schools.context import active_school

from . import recap
from .models import Assessment


def _filename(text):
    """Nama file aman: karakter yang dilarang Windows diganti tanda minus."""
    return re.sub(r'[\/:*?"<>|]+', "-", text)[:100] + ".xlsx"


class ClassroomAssessmentRecapView(APIView):
    """Rekap asesmen satu kelas (siswa x asesmen). Admin: semua kelas; guru: kelas yang ia walikan.
    `export=True` -> Excel."""

    permission_classes = [IsAdminOrTeacher]
    export = False

    def get(self, request, classroom_id):
        classrooms = Classroom.objects.filter(school=active_school(request)).select_related(
            "homeroom_teacher"
        )
        if request.user.role == Role.TEACHER:
            classrooms = classrooms.filter(homeroom_teacher=request.user)
        classroom = get_object_or_404(classrooms, pk=classroom_id)
        data = recap.classroom_recap(classroom)
        if not self.export:
            return Response(data)
        name = f"Rekap Asesmen {classroom.name} {classroom.academic_year}"
        return template_response(recap.classroom_recap_xlsx(data), _filename(name))


class AssessmentGroupsView(APIView):
    """Daftar asesmen terbit sekolah aktif, digabung per mapel + judul + tahun ajaran (admin)."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(recap.assessment_groups(active_school(request)))


class AssessmentGroupRecapView(APIView):
    """Rekap satu asesmen di semua kelas yang memakainya (admin). `export=True` -> Excel."""

    permission_classes = [IsAdmin]
    export = False

    def get(self, request, pk):
        assessment = get_object_or_404(
            Assessment.objects.filter(
                teaching_assignment__classroom__school=active_school(request), is_published=True
            ).select_related("teaching_assignment__subject", "teaching_assignment__classroom__school"),
            pk=pk,
        )
        data = recap.group_recap(assessment)
        if not self.export:
            return Response(data)
        name = f"Rekap {data['subject_name']} - {data['title']} {data['academic_year']}"
        return template_response(recap.group_recap_xlsx(data), _filename(name))
