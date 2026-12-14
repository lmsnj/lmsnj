from django.db import transaction
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role, User
from apps.accounts.permissions import IsAdmin, IsAdminOrTeacher
from apps.common.excel import import_response, is_dry_run, template_response
from apps.common.mixins import ProtectedDeleteMixin
from apps.schools.context import active_school

from . import committee, excel, services
from .models import ExamCommittee, ExamEvent, ExamRequirement
from .permissions import ExamEventPermission
from .serializers import (
    ExamCommitteeSerializer,
    ExamEventSerializer,
    ExamRequirementSerializer,
    ParticipantUpdateSerializer,
    ReorderRequirementsSerializer,
)


class ResetTokenSerializer(serializers.Serializer):
    student = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role=Role.STUDENT))
    classroom = serializers.IntegerField()


class ExamEventViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """Acara ujian sekolah aktif. Admin mengatur acara, syarat, pengecualian, dan ruang;
    wali kelas melihat kelayakan & kartu kelasnya serta mencentang persetujuan wali kelas;
    petugas syarat tambahan membuka semua kelas acara dan mengisi syaratnya saja."""

    serializer_class = ExamEventSerializer
    permission_classes = [ExamEventPermission]
    search_fields = ["name"]
    protected_message = (
        "Acara ini masih dipakai sebagai syarat lembar asesmen. Lepaskan dulu dari asesmennya."
    )

    def get_queryset(self):
        return (
            ExamEvent.objects.filter(school=active_school(self.request))
            .select_related("school")
            .prefetch_related("requirements__checkers")
        )

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def classrooms_of(self, event):
        """Kelas acara yang boleh dibuka: admin & petugas syarat tambahan semua, wali kelas kelasnya."""
        classrooms = services.event_classrooms(event)
        user = self.request.user
        if not (user.is_admin_role or services.is_requirement_checker(user, event)):
            classrooms = classrooms.filter(homeroom_teacher=user)
        return classrooms

    def get_classroom(self, event, classroom_id):
        if not str(classroom_id).isdigit():
            raise ValidationError({"classroom": "Pilih kelas."})
        return get_object_or_404(
            self.classrooms_of(event).select_related("homeroom_teacher"), pk=classroom_id
        )

    @action(detail=True)
    def classrooms(self, request, pk=None):
        """Kelas yang ikut acara ini (guru: kelas yang ia walikan)."""
        classrooms = (
            self.classrooms_of(self.get_object())
            .select_related("homeroom_teacher")
            .annotate(student_count=Count("students", filter=Q(students__is_active=True)))
            .order_by("grade", "name")
        )
        return Response(
            [
                {
                    "id": c.id,
                    "name": c.name,
                    "grade": c.grade,
                    "homeroom_teacher_name": c.homeroom_teacher.full_name if c.homeroom_teacher else None,
                    "student_count": c.student_count,
                }
                for c in classrooms
            ]
        )

    # Wali kelas juga boleh PUT (centang persetujuan); kelasnya dibatasi di get_classroom.
    @action(detail=True, methods=["get", "put"], permission_classes=[IsAdminOrTeacher])
    def eligibility(self, request, pk=None):
        """GET ?classroom=<id>: status syarat setiap siswa.
        PUT {classroom, records}: simpan centang wali kelas (wali kelas/admin), pengecualian & ruang (admin).
        """
        event = self.get_object()
        if request.method == "PUT":
            serializer = ParticipantUpdateSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            classroom = self.get_classroom(event, serializer.validated_data["classroom"])
            services.save_participants(event, classroom, serializer.validated_data["records"], request.user)
        else:
            classroom = self.get_classroom(event, request.query_params.get("classroom", ""))
        rows = services.evaluate_classroom(event, classroom)
        user = request.user
        return Response(
            {
                "classroom": classroom.id,
                # Apa saja yang boleh diubah pengguna ini di kelas ini (tampilan isian di frontend).
                "can_homeroom": user.is_admin_role or classroom.homeroom_teacher_id == user.id,
                "editable_requirements": [
                    req.id for req in event.requirements.all() if services.can_check(user, req, classroom)
                ],
                "classroom_name": classroom.name,
                "homeroom_teacher_name": (
                    classroom.homeroom_teacher.full_name if classroom.homeroom_teacher else None
                ),
                "eligible_count": sum(row["eligible"] for row in rows),
                "rows": rows,
            }
        )

    @action(detail=True, url_path="import-template", permission_classes=[IsAdminOrTeacher])
    def import_template(self, request, pk=None):
        """Template Excel kelengkapan syarat: siswa kelas yang boleh dibuka + kolom syarat milik pengguna."""
        event = self.get_object()
        content = excel.build_template(event, request.user, self.classrooms_of(event))
        return template_response(content, f"Syarat Kartu Ujian - {event.name}.xlsx")

    @action(detail=True, methods=["post"], url_path="import", permission_classes=[IsAdminOrTeacher])
    def import_requirements(self, request, pk=None):
        """multipart `file`, `dry_run`: periksa / simpan isian syarat dari template (semua atau tidak sama sekali)."""
        event = self.get_object()
        rows, records = excel.parse(event, request.user, self.classrooms_of(event), request.FILES.get("file"))
        return import_response(rows, is_dry_run(request), lambda: excel.save(event, request.user, records))

    @action(detail=True)
    def cards(self, request, pk=None):
        """GET ?classroom=<id>: data kartu ujian siswa yang memenuhi syarat (atau dikecualikan).
        Token kartu dibuat di sini saat kartu pertama kali dibuka/dicetak (sesudahnya tetap sama)."""
        event = self.get_object()
        classroom = self.get_classroom(event, request.query_params.get("classroom", ""))
        rows = services.evaluate_classroom(event, classroom)
        tokens = services.ensure_tokens(event, [row["student"] for row in rows if row["eligible"]])
        return Response(
            {
                "event": ExamEventSerializer(event, context=self.get_serializer_context()).data,
                "school": {"id": event.school.id, "name": event.school.name, "slogan": event.school.slogan},
                "classroom": classroom.id,
                "classroom_name": classroom.name,
                "homeroom_teacher_name": (
                    classroom.homeroom_teacher.full_name if classroom.homeroom_teacher else None
                ),
                "skipped_count": sum(not row["eligible"] for row in rows),
                "cards": [
                    {
                        "student": row["student"],
                        "student_name": row["student_name"],
                        "nis": row["nis"],
                        "exam_number": row["exam_number"],
                        "room": row["room"],
                        "token": tokens[row["student"]],
                    }
                    for row in rows
                    if row["eligible"]
                ],
            }
        )

    @action(detail=True, methods=["post"], url_path="reset-token", permission_classes=[IsAdmin])
    def reset_token(self, request, pk=None):
        """{student, classroom}: buat token baru (kartu hilang). Kartu lama tidak berlaku, cetak ulang."""
        event = self.get_object()
        serializer = ResetTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        classroom = self.get_classroom(event, serializer.validated_data["classroom"])
        student = serializer.validated_data["student"]
        if student.classroom_id != classroom.id:
            raise ValidationError({"student": f"Bukan siswa kelas {classroom.name}."})
        token = services.reset_token(event, student, request.user)
        return Response(
            {
                "detail": f"Token baru untuk {student.full_name}: {token}. Cetak ulang kartunya.",
                "token": token,
            }
        )


class ExamRequirementViewSet(viewsets.ModelViewSet):
    """Syarat tambahan kartu ujian (khusus admin). Filter `?event=`."""

    serializer_class = ExamRequirementSerializer
    permission_classes = [IsAdmin]
    filterset_fields = ["event"]
    pagination_class = None

    def get_queryset(self):
        return ExamRequirement.objects.filter(event__school=active_school(self.request)).prefetch_related(
            "checkers"
        )

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "school": active_school(self.request)}

    def perform_create(self, serializer):
        last = serializer.validated_data["event"].requirements.aggregate(top=Max("order"))["top"]
        serializer.save(order=(last or 0) + 1)

    @action(detail=False, methods=["post"])
    def reorder(self, request):
        """{event, requirements: [id urut]}: ubah urutan syarat tambahan satu acara."""
        serializer = ReorderRequirementsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = get_object_or_404(
            ExamEvent, pk=serializer.validated_data["event"], school=active_school(request)
        )
        ids = serializer.validated_data["requirements"]
        if sorted(ids) != sorted(event.requirements.values_list("id", flat=True)):
            raise ValidationError({"requirements": "Daftar syarat tidak lengkap atau bukan milik acara ini."})
        with transaction.atomic():
            for order, requirement_id in enumerate(ids, start=1):
                ExamRequirement.objects.filter(pk=requirement_id).update(order=order)
        return Response(self.get_serializer(event.requirements.all(), many=True).data)


class ExamCommitteeViewSet(viewsets.ModelViewSet):
    """Panitia ujian sekolah aktif. Kelola: admin. `access/`: apakah user yang login panitia (untuk menu)."""

    serializer_class = ExamCommitteeSerializer
    permission_classes = [IsAdmin]
    pagination_class = None
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        return (
            ExamCommittee.objects.filter(school=active_school(self.request))
            .select_related("user")
            .order_by("user__full_name")
        )

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "school": active_school(self.request)}

    def perform_create(self, serializer):
        serializer.save(school=active_school(self.request))

    @action(detail=False, permission_classes=[IsAdminOrTeacher])
    def access(self, request):
        return Response({"allowed": committee.request_is_committee(request)})
