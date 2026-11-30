from django.shortcuts import get_object_or_404
from rest_framework import serializers, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import Classroom
from apps.accounts.models import Role, User
from apps.accounts.permissions import IsAdmin
from apps.common.excel import template_response
from apps.materials.models import Material
from apps.school_settings.services import feature_enabled, get_setting
from apps.schools.context import active_school, require_school

from . import letters, services
from .access import CanMonitor, access_for
from .activity import FEATURE, record
from .export import build_workbook
from .models import ActivityAction, LeadershipAccess
from .periods import period_from_request


class AccessView(APIView):
    """GET: apakah akun ini boleh membuka Monitoring di sekolah aktif (untuk menu)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        school = active_school(request)
        # can_issue = Kepala Sekolah boleh menerbitkan surat teguran (Tahap 8b).
        return Response(
            {**access_for(request.user, school), "can_issue": letters.can_issue(request.user, school)}
        )


class ActivityLogView(APIView):
    """POST {action: "presentasi", material?}: catat aktivitas yang tidak lewat endpoint lain
    (mode presentasi dibuka di browser). Tanpa fitur menyala = tidak dicatat (tetap 204)."""

    permission_classes = [IsAuthenticated]
    allowed_actions = {ActivityAction.PRESENTATION}

    def post(self, request):
        if request.user.role == Role.STUDENT:
            return Response(status=status.HTTP_204_NO_CONTENT)
        action = request.data.get("action")
        if action not in self.allowed_actions:
            raise ValidationError({"action": "Aksi tidak dikenal."})
        school = active_school(request)
        if school is not None and feature_enabled(school, FEATURE):
            material = None
            material_id = request.data.get("material")
            if material_id and str(material_id).isdigit():
                material = (
                    Material.objects.select_related("teaching_assignment")
                    .filter(pk=material_id, teaching_assignment__classroom__school=school)
                    .first()
                )
            record(request.user, school, action, material, "material")
        return Response(status=status.HTTP_204_NO_CONTENT)


class MonitoringView(APIView):
    """Dasar endpoint laporan: sekolah aktif + periode dari query string."""

    permission_classes = [CanMonitor]

    def school(self):
        return require_school(self.request)

    def period(self):
        default = get_setting(self.school(), "monitoring.periode_default")
        return period_from_request(self.request.query_params, default)

    def filters(self):
        return services.parse_filters(self.request.query_params)


class OptionsView(MonitoringView):
    def get(self, request):
        return Response(services.filter_options(self.school()))


class SummaryView(MonitoringView):
    def get(self, request):
        return Response(services.school_summary(self.school(), self.period(), self.filters()))


class TeacherListView(MonitoringView):
    def get(self, request):
        return Response(services.teacher_progress(self.school(), self.period(), self.filters()))


class TeacherDetailView(MonitoringView):
    def get(self, request, pk):
        school = self.school()
        teacher = get_object_or_404(
            User, pk=pk, schools=school, role__in=[Role.TEACHER, Role.ADMIN], is_active=True
        )
        return Response(services.teacher_detail(school, teacher, self.period()))


class ClassroomReportView(MonitoringView):
    def get(self, request, pk):
        school = self.school()
        classroom = get_object_or_404(
            Classroom.objects.select_related("homeroom_teacher"), pk=pk, school=school
        )
        return Response(services.classroom_report(school, classroom, self.period()))


class StudentReportView(MonitoringView):
    def get(self, request, pk):
        school = self.school()
        student = get_object_or_404(
            User.objects.select_related("classroom"), pk=pk, schools=school, role=Role.STUDENT
        )
        return Response(services.student_report(school, student, self.period()))


class AlertsView(MonitoringView):
    def get(self, request):
        return Response(services.alerts(self.school(), self.period(), self.filters()))


class ExportView(MonitoringView):
    def get(self, request):
        school, period, filters = self.school(), self.period(), self.filters()
        content = build_workbook(
            school,
            services.school_summary(school, period, filters),
            services.teacher_progress(school, period, filters),
            services.alerts(school, period, filters),
        )
        filename = f"monitoring-{school.code}-{period['date_from']}-{period['date_to']}.xlsx"
        return template_response(content, filename)


# --- Akses pimpinan (dikelola admin sekolah) ---


class LeadershipAccessSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.full_name", read_only=True)
    user_role = serializers.CharField(source="user.get_role_display", read_only=True)
    position_label = serializers.CharField(source="get_position_display", read_only=True)

    class Meta:
        model = LeadershipAccess
        fields = ["id", "user", "user_name", "user_role", "position", "position_label", "note", "is_active"]

    def validate_user(self, user):
        school = self.context["school"]
        if self.instance and self.instance.user_id != user.pk:
            raise serializers.ValidationError("Akun tidak bisa diganti. Hapus lalu tambahkan akun lain.")
        if user.role not in (Role.TEACHER, Role.ADMIN) or not user.schools.filter(pk=school.pk).exists():
            raise serializers.ValidationError("Pilih akun guru atau admin yang terdaftar di sekolah ini.")
        others = LeadershipAccess.objects.filter(school=school, user=user)
        if self.instance:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError("Akun ini sudah punya jabatan. Ubah jabatannya saja.")
        return user


class LeadershipAccessViewSet(viewsets.ModelViewSet):
    """Daftar jabatan pimpinan sekolah aktif (Kepala Sekolah, Waka, ...). Khusus admin."""

    serializer_class = LeadershipAccessSerializer
    permission_classes = [IsAdmin]
    pagination_class = None

    def get_queryset(self):
        return (
            LeadershipAccess.objects.filter(school=require_school(self.request))
            .select_related("user")
            .order_by("position", "user__full_name")
        )

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "school": require_school(self.request)}

    def perform_create(self, serializer):
        serializer.save(school=require_school(self.request))
