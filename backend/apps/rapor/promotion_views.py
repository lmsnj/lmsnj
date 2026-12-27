"""API kenaikan kelas (Tahap 3 langkah 3c): /api/rapor/promotion/...

Akses: melihat = pengelola rapor, pimpinan, wali kelas rombel. Keputusan Naik / Tidak Naik = wali kelas rombel, admin,
Waka Kurikulum (PRD: wali kelas mengisi status naik). Terapkan saran & proses ke rombel tujuan = admin & Waka Kurikulum.
Daftar tinggal kelas untuk menu Tahun Ajaran Baru LMS = admin."""

from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.schools.context import require_school

from . import access, graduation, promotions
from .access import RaporAccess
from .graduation_views import GraduationContext


class PromotionSheetView(APIView):
    """GET ?class_group= : lembar kenaikan. PUT {class_group, records}: simpan keputusan."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = GraduationContext(request, request.query_params)
        final_grade = graduation.is_final_grade(ctx.group)
        data = {"students": [], "targets": []} if final_grade else promotions.sheet(ctx.group)
        return Response(
            {
                "class_group": {"id": ctx.group.id, "name": ctx.group.name, "grade": ctx.group.grade,
                                "academic_year": ctx.group.academic_year},
                "final_grade": final_grade,
                "can_edit": not final_grade and ctx.status,
                "can_process": not final_grade and ctx.full,
                **data,
            }
        )  # fmt: skip

    def put(self, request):
        ctx = GraduationContext(request, request.data)
        if not ctx.status:
            raise PermissionDenied("Anda tidak dapat mengubah keputusan kenaikan rombel ini.")
        return Response(
            {"changed": promotions.save_records(ctx.group, request.data.get("records"), ctx.user)}
        )


class PromotionSuggestView(APIView):
    """POST {class_group}: terapkan saran (memenuhi kriteria -> Naik)."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = GraduationContext(request, request.data)
        ctx.require_full()
        return Response({"changed": promotions.apply_suggestions(ctx.group, ctx.user)})


class PromotionProcessView(APIView):
    """POST {class_group, dry_run}: pratinjau / masukkan siswa ke rombel tujuan tahun berikutnya."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = GraduationContext(request, request.data)
        ctx.require_full()
        dry_run = str(request.data.get("dry_run", "true")).lower() != "false"
        return Response(promotions.process(ctx.group, ctx.user, dry_run=dry_run))


class PromotionHoldBackView(APIView):
    """GET ?year= : akun LMS siswa Tidak Naik / Tidak Lulus menurut rapor (dibaca menu Tahun Ajaran Baru LMS)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        if not access.is_operator(request.user):
            raise PermissionDenied("Hanya admin yang dapat melihat daftar ini.")
        return Response(
            promotions.hold_back_users(require_school(request), request.query_params.get("year", ""))
        )
