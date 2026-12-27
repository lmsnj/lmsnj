"""API dokumen terbit & verifikasi (Tahap 4 langkah 4b: RPT-G04, H10..H12).

- GET  /api/rapor/documents/?class_group=&kind=&valid=1|0&q=   daftar dokumen terbit (pimpinan & operator)
- POST /api/rapor/documents/{id}/revoke/ {reason}              cabut dokumen (admin / Waka Kurikulum)
- GET  /api/rapor/verify/{kode}/                                halaman verifikasi PUBLIK (tanpa login, dibatasi)
"""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from apps.schools.context import require_school

from . import access, documents
from .access import RaporAccess
from .models import DocumentIssue


class DocumentSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    code = serializers.SerializerMethodField()
    valid = serializers.BooleanField(source="is_valid", read_only=True)
    issued_by_name = serializers.CharField(source="issued_by.full_name", default="", read_only=True)
    revoked_by_name = serializers.CharField(source="revoked_by.full_name", default="", read_only=True)

    class Meta:
        model = DocumentIssue
        fields = [
            "id", "kind", "kind_label", "code", "valid", "number", "student", "student_name", "nisn", "class_name",
            "period", "place_date", "signer_name", "issued_at", "issued_by_name", "revoked_at", "revoked_reason",
            "revoked_by_name", "replaced_by",
        ]  # fmt: skip

    def get_code(self, obj):
        return documents.format_code(obj.code)


class DocumentListView(generics.ListAPIView):
    permission_classes = [RaporAccess]
    serializer_class = DocumentSerializer

    def get_queryset(self):
        school = require_school(self.request)
        if not access.sees_all_grades(self.request.user, school):
            raise PermissionDenied("Daftar dokumen terbit hanya untuk pimpinan dan pengelola rapor.")
        queryset = DocumentIssue.objects.filter(school=school).select_related("issued_by", "revoked_by")
        params = self.request.query_params
        if params.get("class_group"):
            queryset = queryset.filter(class_group_id=params["class_group"])
        if params.get("kind"):
            queryset = queryset.filter(kind=params["kind"])
        if params.get("valid") in ("1", "0"):
            queryset = queryset.filter(revoked_at__isnull=params["valid"] == "1")
        if params.get("q"):
            text = params["q"].strip()
            queryset = queryset.filter(
                Q(student_name__icontains=text)
                | Q(number__icontains=text)
                | Q(code=documents.normalize_code(text))
            )
        return queryset.order_by("-issued_at", "-id")


class DocumentRevokeView(APIView):
    permission_classes = [RaporAccess]

    def post(self, request, pk):
        school = require_school(request)
        if not access.is_curriculum_lead(request.user, school):
            raise PermissionDenied("Hanya admin sekolah atau Waka Kurikulum yang dapat mencabut dokumen.")
        document = get_object_or_404(DocumentIssue, school=school, pk=pk)
        if not document.is_valid:
            raise ValidationError({"detail": "Dokumen ini sudah tidak berlaku."})
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            raise ValidationError({"reason": "Tulis alasan pencabutan."})
        documents.revoke(document, reason[:255], request.user)
        return Response(DocumentSerializer(document).data)


class VerifyThrottle(SimpleRateThrottle):
    """Cegah menebak kode secara massal: 30 permintaan per menit per IP."""

    scope = "rapor_verify"
    rate = "30/min"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class VerifyView(APIView):
    """Halaman verifikasi publik: dibuka dari QR di dokumen, tanpa login (RPT-H11)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [VerifyThrottle]

    def get(self, request, code):
        document = (
            DocumentIssue.objects.select_related("school", "replaced_by")
            .filter(code=documents.normalize_code(code))
            .first()
        )
        if document is None:
            raise NotFound("Kode verifikasi tidak dikenal. Periksa kembali kode pada dokumen.")
        return Response(documents.public_data(document))
