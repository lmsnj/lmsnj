"""API surat teguran, kop surat, dan nomor WhatsApp guru (Monitoring Tahap 8b)."""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role, User
from apps.school_settings.services import feature_enabled, get_setting
from apps.schools.context import require_school

from . import letters
from .access import access_for
from .models import Letterhead, LetterLevel, LetterStatus, TeacherContact, WarningLetter
from .periods import period_from_request


class LetterheadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Letterhead
        fields = [
            "foundation",
            "official_name",
            "tagline",
            "region",
            "address",
            "phone",
            "fax",
            "email",
            "website",
            "npsn",
            "city",
            "number_format",
            "greeting_open",
            "greeting_close",
        ]

    def validate_number_format(self, value):
        value = (value or "").strip()
        if "{no}" not in value:
            raise serializers.ValidationError("Format nomor wajib memuat {no} (nomor urut).")
        return value


class LetterheadView(APIView):
    """GET: kop surat sekolah aktif (pimpinan, admin, guru penerima surat). PUT: admin."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        school = require_school(request)
        head = Letterhead.objects.filter(school=school).first() or Letterhead(school=school)
        return Response(
            {
                **LetterheadSerializer(head).data,
                "preview": letters.letterhead_data(school),
                "next_number": letters.preview_number(school),
            }
        )

    def put(self, request):
        if not request.user.is_admin_role:
            raise PermissionDenied("Hanya admin yang dapat mengubah kop surat.")
        school = require_school(request)
        head = Letterhead.objects.filter(school=school).first() or Letterhead(school=school)
        serializer = LetterheadSerializer(head, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(school=school)
        return self.get(request)


class ContactView(APIView):
    """GET/PUT {whatsapp}: nomor WA akun. Boleh: pemilik akun, admin sekolah itu, Kepala Sekolah."""

    permission_classes = [IsAuthenticated]

    def target(self, request, pk):
        school = require_school(request)
        user = get_object_or_404(User, pk=pk, schools=school, role__in=[Role.TEACHER, Role.ADMIN])
        me = request.user
        if not (me.pk == user.pk or me.is_admin_role or letters.can_issue(me, school)):
            raise PermissionDenied("Anda tidak boleh melihat atau mengubah nomor ini.")
        return user

    def get(self, request, pk):
        return Response({"user": pk, "whatsapp": letters.whatsapp_of(self.target(request, pk))})

    def put(self, request, pk):
        user = self.target(request, pk)
        number = letters.normalize_whatsapp(request.data.get("whatsapp"))
        TeacherContact.objects.update_or_create(user=user, defaults={"whatsapp": number})
        return Response({"user": pk, "whatsapp": number})


EDITABLE = ("teacher", "level", "subject", "body", "period_from", "period_to", "snapshot")


class WarningLetterSerializer(serializers.ModelSerializer):
    teacher_name = serializers.CharField(source="teacher.full_name", read_only=True)
    teacher_nip = serializers.CharField(source="teacher.nip", read_only=True)
    level_label = serializers.CharField(source="get_level_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = WarningLetter
        fields = [
            "id",
            "teacher",
            "teacher_name",
            "teacher_nip",
            "number",
            "level",
            "level_label",
            "subject",
            "body",
            "period_from",
            "period_to",
            "snapshot",
            "letterhead",
            "signer_name",
            "signer_nip",
            "signer_title",
            "issued_on",
            "created_at",
            "read_at",
            "whatsapp_sent_at",
            "status",
            "status_label",
            "cancel_reason",
            "cancelled_at",
        ]
        read_only_fields = [
            "number",
            "letterhead",
            "signer_name",
            "signer_nip",
            "signer_title",
            "issued_on",
            "created_at",
            "read_at",
            "whatsapp_sent_at",
            "status",
            "cancel_reason",
            "cancelled_at",
        ]
        extra_kwargs = {"body": {"max_length": 10000}}

    def validate_teacher(self, teacher):
        school = self.context["school"]
        if teacher.role != Role.TEACHER or not teacher.schools.filter(pk=school.pk).exists():
            raise serializers.ValidationError("Pilih guru di sekolah ini.")
        return teacher

    def validate_level(self, level):
        if level not in LetterLevel.values:
            raise serializers.ValidationError("Tingkat teguran tidak dikenal.")
        return level

    def validate_body(self, body):
        if len(body.strip()) < 30:
            raise serializers.ValidationError("Isi surat terlalu pendek.")
        return body.strip()


class WarningLetterViewSet(viewsets.ReadOnlyModelViewSet):
    """Surat teguran sekolah aktif.

    - Pimpinan yang boleh membuka Monitoring: semua surat (?teacher=); Kepala Sekolah boleh
      menerbitkan (POST), membatalkan, dan mencatat sudah dibagikan lewat WA.
    - Guru lain: hanya surat miliknya (?mine=1 juga untuk pimpinan) dan boleh menandai "dibaca".
    Fitur `monitoring` harus menyala.
    """

    serializer_class = WarningLetterSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def school(self):
        school = require_school(self.request)
        if not feature_enabled(school, "monitoring"):
            raise PermissionDenied("Fitur Monitoring belum dinyalakan di sekolah ini.")
        return school

    def get_queryset(self):
        school = self.school()
        user = self.request.user
        rows = WarningLetter.objects.filter(school=school).select_related("teacher")
        params = self.request.query_params
        if params.get("mine") or not access_for(user, school)["allowed"]:
            rows = rows.filter(teacher=user)
        elif params.get("teacher", "").isdigit():
            rows = rows.filter(teacher_id=params["teacher"])
        return rows.order_by("-created_at", "-id")

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "school": self.school()}

    def require_headmaster(self):
        if not letters.can_issue(self.request.user, self.school()):
            raise PermissionDenied("Hanya Kepala Sekolah yang dapat menerbitkan surat teguran.")

    def create(self, request):
        self.require_headmaster()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        letter = letters.issue_letter(self.school(), request.user, data["teacher"], data)
        return Response(self.get_serializer(letter).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def draft(self, request):
        """?teacher=&period=...: rancangan isi surat dari data Monitoring."""
        self.require_headmaster()
        school = self.school()
        teacher_id = request.query_params.get("teacher", "")
        teacher = get_object_or_404(
            User, pk=int(teacher_id) if teacher_id.isdigit() else 0, schools=school, role=Role.TEACHER
        )
        default = get_setting(school, "monitoring.periode_default")
        period = period_from_request(request.query_params, default)
        return Response(letters.draft_letter(school, teacher, period))

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        rows = WarningLetter.objects.filter(
            school=self.school(), teacher=request.user, status=LetterStatus.SENT, read_at__isnull=True
        )
        return Response({"count": rows.count()})

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        letter = self.get_object()
        if letter.teacher_id != request.user.pk:
            raise PermissionDenied("Hanya guru penerima yang dapat menandai surat ini dibaca.")
        if letter.read_at is None:
            letter.read_at = timezone.now()
            letter.save(update_fields=["read_at"])
        return Response(self.get_serializer(letter).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        self.require_headmaster()
        letter = letters.cancel_letter(self.get_object(), request.data.get("reason"))
        return Response(self.get_serializer(letter).data)

    @action(detail=True, methods=["post"])
    def whatsapp(self, request, pk=None):
        """Catat bahwa surat dibagikan lewat WA (tautan wa.me dibuka di browser)."""
        self.require_headmaster()
        letter = self.get_object()
        letter.whatsapp_sent_at = timezone.now()
        letter.save(update_fields=["whatsapp_sent_at"])
        return Response(self.get_serializer(letter).data)
