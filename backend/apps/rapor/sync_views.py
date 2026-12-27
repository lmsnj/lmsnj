"""API Ambil dari LMS: GET/POST /api/rapor/lms-sync/ (khusus operator rapor)."""

from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.excel import is_dry_run
from apps.schools.context import require_school

from . import access, history_import, lms_sync
from .access import RaporAccess


class LmsSyncView(APIView):
    """GET ?academic_year= : tahun ajaran kelas LMS + jurusan dan kode program usulannya.
    POST {academic_year, codes: {jurusan: kode}, curricula, remove_missing, dry_run}: pratinjau / simpan."""

    permission_classes = [RaporAccess]

    def context(self, request, year):
        if not access.is_operator(request.user):
            raise PermissionDenied("Hanya admin yang dapat mengambil data dari LMS.")
        school = require_school(request)
        years = lms_sync.academic_years(school)
        if not years:
            raise ValidationError({"detail": "Belum ada kelas di LMS untuk sekolah ini."})
        year = year or years[0]
        if year not in years:
            raise ValidationError({"academic_year": "Tidak ada kelas LMS pada tahun ajaran ini."})
        return school, years, year

    def get(self, request):
        school, years, year = self.context(request, request.query_params.get("academic_year"))
        return Response(
            {"academic_years": years, "academic_year": year, "majors": lms_sync.majors(school, year)}
        )

    def post(self, request):
        data = request.data
        school, _, year = self.context(request, data.get("academic_year"))
        codes = data.get("codes") or {}
        if not isinstance(codes, dict) or any(not str(v or "").strip() for v in codes.values()):
            raise ValidationError({"codes": "Setiap jurusan wajib diberi kode program."})
        result = lms_sync.run(
            school, year, codes={str(k): str(v) for k, v in codes.items()},
            curricula=data.get("curricula") is True, remove_missing=data.get("remove_missing") is True,
            dry_run=is_dry_run(request),
        )  # fmt: skip
        return Response({"academic_year": year, **result})


class HistoryImportView(APIView):
    """POST multipart {file, dry_run, program?, semesters? ("1,2"), confirm_update?}: impor rapor lama (Tahap 2d):
    CAPAIAN SMT n -> bank deskripsi, LEGER SMT n -> nilai & data wali kelas. Khusus operator rapor."""

    permission_classes = [RaporAccess]

    def post(self, request):
        if not access.is_operator(request.user):
            raise PermissionDenied("Hanya admin yang dapat mengimpor rapor lama.")
        school = require_school(request)
        data = request.data
        program = str(data.get("program") or "").strip()
        if program and not program.isdigit():
            raise ValidationError({"program": "Program keahlian tidak valid."})
        semesters = [
            int(s) for s in str(data.get("semesters") or "").replace(" ", "").split(",") if s.isdigit()
        ]
        result = history_import.run_import(
            school, request.user, request.FILES.get("file"), program_id=int(program) if program else None,
            semesters=semesters, dry_run=is_dry_run(request),
            confirm_update=str(data.get("confirm_update", "")).lower() == "true",
            create_subjects=str(data.get("create_subjects", "")).lower() == "true",
            round_scores=str(data.get("round_scores", "")).lower() == "true",
        )  # fmt: skip
        return Response(result)
