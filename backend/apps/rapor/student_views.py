"""API Buku Induk (RPT-B01..B03): /api/rapor/students/."""

import io

from django.db.models import Exists, OuterRef, Q, Subquery
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.common.excel import HEADER_FILL, is_dry_run, template_response
from apps.common.files import delete_file, file_response
from apps.common.pagination import StandardPagination

from . import access, conversion, photos, student_import, student_reports, students, trend
from .access import OperatorWrite
from .models import ClassGroup, ClassMember, Student
from .serializers import StudentPublicSerializer, StudentSerializer
from .views import SchoolScopedViewSet


class StudentViewSet(SchoolScopedViewSet):
    """Baca: operator & pimpinan semua siswa, guru hanya siswa perwaliannya (data pribadi hanya untuk operator & wali
    kelas siswa itu). Tulis & impor: operator."""

    queryset = Student.objects.select_related("user")
    serializer_class = StudentSerializer
    permission_classes = [OperatorWrite]
    pagination_class = StandardPagination
    protected_message = "Siswa ini tidak dapat dihapus karena sudah punya nilai atau tercatat di rombel."

    def homeroom_student_ids(self):
        if not hasattr(self, "_homeroom_ids"):
            self._homeroom_ids = set(
                ClassMember.objects.filter(
                    class_group__homeroom_teacher=self.request.user, school=self.school()
                ).values_list("student_id", flat=True)
            )
        return self._homeroom_ids

    def full_access(self, student=None):
        if access.is_operator(self.request.user):
            return True
        return student is not None and student.pk in self.homeroom_student_ids()

    def get_queryset(self):
        params = self.request.query_params
        # Rombel yang ditampilkan = rombel pada tahun ajaran / rombel yang disaring, tanpa penyaring = yang terbaru.
        memberships = ClassMember.objects.filter(student=OuterRef("pk"))
        if params.get("academic_year"):
            memberships = memberships.filter(class_group__academic_year=params["academic_year"])
        if params.get("class_group"):
            memberships = memberships.filter(class_group_id=params["class_group"])
        latest = memberships.order_by("-class_group__academic_year", "-id").values("class_group__name")[:1]
        queryset = super().get_queryset().annotate(latest_group=Subquery(latest))
        if params.get("academic_year"):
            queryset = queryset.filter(Exists(memberships))
        if params.get("search"):
            term = params["search"].strip()
            queryset = queryset.filter(
                Q(full_name__icontains=term) | Q(nis__icontains=term) | Q(nisn__icontains=term)
            )
        if params.get("class_group"):
            queryset = queryset.filter(memberships__class_group_id=params["class_group"])
        if params.get("status"):
            queryset = queryset.filter(status=params["status"])
        if params.get("without_group_in"):
            # Pilihan "Tambah anggota": siswa yang belum masuk rombel mana pun di tahun ajaran itu.
            queryset = queryset.exclude(memberships__class_group__academic_year=params["without_group_in"])
        if not access.sees_all_grades(self.request.user, self.school()) or (
            params.get("mine") and not access.is_operator(self.request.user)
        ):
            queryset = queryset.filter(pk__in=self.homeroom_student_ids())
        return queryset.order_by("full_name", "id")

    def can_view_grades(self, student):
        """Grafik nilai (RPT-L01): pimpinan & operator semua siswa, wali kelas siswa rombelnya (tahun mana pun)."""
        return (
            access.sees_all_grades(self.request.user, self.school())
            or student.pk in self.homeroom_student_ids()
        )

    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.filter_queryset(self.get_queryset()))
        context = self.get_serializer_context()
        data = []
        for s in page:
            row = (StudentSerializer if self.full_access(s) else StudentPublicSerializer)(
                s, context=context
            ).data
            data.append({**row, "can_view_grades": self.can_view_grades(s)})
        return self.get_paginated_response(data)

    @action(detail=True, methods=["get"])
    def trend(self, request, pk=None):
        """?versi=resmi|murni : perkembangan nilai lintas semester (RPT-L01..L02)."""
        student = self.get_object()
        if not self.can_view_grades(student):
            raise PermissionDenied("Grafik nilai hanya untuk pimpinan, admin, dan wali kelas siswa ini.")
        return Response(trend.build(student, conversion.clean_version(request.query_params.get("versi"))))

    @action(detail=True, methods=["get"])
    def reports(self, request, pk=None):
        """Rapor semester siswa ini yang sudah bernilai, terbaru dulu (RPT-B06)."""
        student = self.get_object()
        if not self.can_view_grades(student):
            raise PermissionDenied("Rapor hanya untuk pimpinan, admin, dan wali kelas siswa ini.")
        return Response(student_reports.build(student, request.user, self.school()))

    def retrieve(self, request, *args, **kwargs):
        student = self.get_object()
        serializer = StudentSerializer if self.full_access(student) else StudentPublicSerializer
        data = serializer(student, context=self.get_serializer_context()).data
        data["can_view_grades"] = self.can_view_grades(student)
        data["history"] = [
            {
                "class_group": m.class_group_id,
                "name": m.class_group.name,
                "academic_year": m.class_group.academic_year,
                "number": m.number,
            }
            for m in student.memberships.select_related("class_group").order_by("-class_group__academic_year")
        ]
        return Response(data)

    def destroy(self, request, *args, **kwargs):
        photo = self.get_object().photo
        response = super().destroy(request, *args, **kwargs)
        if response.status_code == status.HTTP_204_NO_CONTENT:
            delete_file(photo)
        return response

    @action(detail=True, methods=["get", "post", "delete"])
    def photo(self, request, pk=None):
        """GET: pas foto (operator & wali kelas siswa itu, seperti data pribadi). POST multipart `file` /
        DELETE: operator."""
        student = self.get_object()
        if request.method == "GET":
            if not self.full_access(student):
                raise PermissionDenied("Pas foto hanya untuk admin dan wali kelas siswa ini.")
            return file_response(student.photo, f"foto-{student.pk}.jpg")
        self.check_operator()
        if request.method == "DELETE":
            photos.remove_photo(student)
        else:
            photos.upload(student, request.FILES.get("file"))
        return Response({"has_photo": bool(student.photo)})

    @action(detail=False, methods=["post"], url_path="photo-import")
    def photo_import(self, request):
        """multipart: file (ZIP, nama file = NISN), dry_run."""
        self.check_operator()
        return Response(photos.run_zip(self.school(), request.FILES.get("file"), dry_run=is_dry_run(request)))

    @action(detail=False, methods=["get"], url_path="photo-summary")
    def photo_summary(self, request):
        """?year= (bawaan tahun ajaran rombel terbaru): jumlah foto terunggah per rombel."""
        year = request.query_params.get("year") or (
            ClassGroup.objects.filter(school=self.school()).order_by("-academic_year")
            .values_list("academic_year", flat=True).first()
        )  # fmt: skip
        return Response({"year": year or "", "class_groups": photos.summary(self.school(), year)})

    @action(detail=False, methods=["get"])
    def summary(self, request):
        """Jumlah siswa & yang belum terhubung ke akun LMS (kembar tidak mungkin ada: dijaga constraint)."""
        base = Student.objects.filter(school=self.school())
        return Response({"total": base.count(), "without_account": base.filter(user__isnull=True).count()})

    @action(detail=False, methods=["get"], url_path="import-template")
    def import_template(self, request):
        """Template satu sheet per rombel tahun ajaran terbaru (atau satu sheet contoh)."""
        workbook = Workbook()
        workbook.remove(workbook.active)
        names = list(
            ClassGroup.objects.filter(school=self.school())
            .order_by("-academic_year", "grade", "name")
            .values_list("academic_year", "name")
        )
        latest = names[0][0] if names else None
        titles = [name for year, name in names if year == latest] or ["NAMA ROMBEL"]
        for title in titles:
            sheet = workbook.create_sheet(title[:31])
            sheet.append(["DATA PESERTA DIDIK"])
            sheet["A1"].font = Font(bold=True, size=13)
            sheet.append([])
            sheet.append(["No", *[label for _, label in students.FIELDS]])
            for cell in sheet[3]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = HEADER_FILL
                cell.alignment = Alignment(wrap_text=True, vertical="center")
            for column in sheet.columns:
                sheet.column_dimensions[column[0].column_letter].width = 18
            # NISN & nomor induk diformat teks agar nol di depan tidak hilang.
            for letter in ("C", "D"):
                for row in range(4, 204):
                    sheet[f"{letter}{row}"].number_format = "@"
        buffer = io.BytesIO()
        workbook.save(buffer)
        return template_response(buffer.getvalue(), "template-buku-induk.xlsx")

    def check_operator(self):
        if not access.is_operator(self.request.user):
            raise PermissionDenied("Hanya admin sekolah yang dapat mengubah buku induk.")

    @action(detail=False, methods=["post"], url_path="import-sheets")
    def import_sheets(self, request):
        self.check_operator()
        return Response({"sheets": student_import.sheet_names(request.FILES.get("file"))})

    @action(detail=False, methods=["post"], url_path="import", url_name="import")
    def import_file(self, request):
        """multipart: file, sheets (dipisah koma, kosong = semua), academic_year (opsional: masukkan ke
        rombel bernama sama dengan sheet), dry_run."""
        self.check_operator()
        sheets = [s for s in str(request.data.get("sheets", "")).split(",") if s.strip()]
        result = student_import.run_import(
            self.school(),
            request.FILES.get("file"),
            sheets=sheets,
            dry_run=is_dry_run(request),
            academic_year=(request.data.get("academic_year") or "").strip() or None,
        )
        return Response(result, status=status.HTTP_200_OK)
