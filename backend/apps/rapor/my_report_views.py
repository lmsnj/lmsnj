"""Rapor di akun siswa (Tahap 4 langkah 4c: RPT-G04).

Siswa melihat rapor semester miliknya yang sudah Final DAN dirilis Waka Kurikulum / admin (Status & Validasi > Rilis ke
siswa). Orang tua belum punya akun LMS, jadi membuka lewat akun siswa (atau PDF yang disimpan siswa). Siswa hanya
menerima data dirinya sendiri; dokumen yang dibuka siswa memakai kode verifikasi yang sama dengan cetakan sekolah.

- GET /api/rapor/my-reports/                          daftar rapor yang sudah dirilis
- GET /api/rapor/my-reports/print/?class_group=&term=  data cetak rapor itu (hanya dirinya); &pratinjau=1 = dibaca di
  layar, tanpa kode verifikasi
"""

from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.school_settings.services import feature_enabled
from apps.schools.context import require_school

from . import conversion, documents, grades, report_print, services, trend
from .access import FEATURE
from .models import ClassMember, ReportState, ReportStatus, Student

NOT_RELEASED = "Rapor ini belum dirilis oleh sekolah."


class StudentRaporAccess(BasePermission):
    """Akun siswa di sekolah yang fitur `rapor`-nya menyala."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated) or user.role != Role.STUDENT:
            raise PermissionDenied("Halaman ini khusus akun siswa.")
        if not feature_enabled(require_school(request), FEATURE):
            raise PermissionDenied("Rapor belum tersedia di sekolah ini.")
        return True


def own_student(request):
    """Data buku induk milik akun siswa ini (None = belum dihubungkan oleh sekolah)."""
    return Student.objects.filter(school=require_school(request), user=request.user).first()


def released_statuses(student):
    """ReportStatus Final & dirilis untuk rombel-rombel siswa itu, terbaru dulu."""
    groups = ClassMember.objects.filter(student=student).values_list("class_group_id", flat=True)
    statuses = (
        ReportStatus.objects.filter(
            class_group_id__in=list(groups), state=ReportState.FINAL, released_at__isnull=False
        )
        .select_related("class_group", "term")
        .order_by("-term__academic_year", "-term__semester")
    )
    # siswa yang keluar sebelum semester itu berakhir tidak punya rapor semester itu (RPT-B04)
    return [s for s in statuses if grades.present_in(student, s.term)]


class MyReportsView(APIView):
    permission_classes = [StudentRaporAccess]

    def get(self, request):
        student = own_student(request)
        if student is None:
            return Response({"linked": False, "reports": []})
        reports = [
            {"class_group": s.class_group_id, "class_group_name": s.class_group.name, "term": s.term_id,
             "academic_year": s.term.academic_year, "semester": s.term.semester,
             "semester_label": s.term.get_semester_display(),
             "semester_number": services.semester_number(s.class_group, s.term), "released_at": s.released_at}
            for s in released_statuses(student)
        ]  # fmt: skip
        return Response({"linked": True, "reports": reports})


class MyReportPrintView(APIView):
    permission_classes = [StudentRaporAccess]

    def get(self, request):
        student = own_student(request)
        if student is None:
            raise NotFound(NOT_RELEASED)
        params = request.query_params
        status = next(
            (s for s in released_statuses(student)
             if str(s.class_group_id) == params.get("class_group") and str(s.term_id) == params.get("term")),
            None,
        )  # fmt: skip
        if status is None:
            raise NotFound(NOT_RELEASED)
        group = status.class_group
        # siswa / orang tua hanya menerima versi resmi (RPT-I05)
        data = report_print.build(group, status.term, [student.id], "resmi")
        if not data["students"]:
            raise NotFound(NOT_RELEASED)
        # Salinan digital (RPT-B09): tanpa gambar tanda tangan & stempel, karena gambarnya bisa diambil dari PDF.
        # Rapor asli bertanda tangan hanya dicetak sekolah.
        data["copy"] = True
        if not params.get("pratinjau"):  # dibaca di layar tidak menerbitkan kode verifikasi (RPT-B08)
            documents.attach(data, "rapor", group, status.term, request.user)
        return Response(data)


class MyTrendView(APIView):
    """GET : perkembangan nilai siswa ini, hanya dari rapor yang sudah dirilis dan selalu versi resmi (RPT-L03)."""

    permission_classes = [StudentRaporAccess]

    def get(self, request):
        student = own_student(request)
        if student is None:
            return Response({"linked": False})
        allowed = {(s.class_group_id, s.term_id) for s in released_statuses(student)}
        return Response({"linked": True, **trend.build(student, conversion.VERSION_OFFICIAL, allowed)})
