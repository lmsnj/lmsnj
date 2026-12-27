"""API dua versi nilai (RPT-I01..I05).

- GET  /api/rapor/conversion-rules/            daftar rangkaian aturan + pilihan formulir (semua staf rapor)
- PUT  /api/rapor/conversion-rules/            simpan satu rangkaian {scope, grade?, program?, subject?,
                                               effective_from, steps: [{kind, params}], original?}
- POST /api/rapor/conversion-rules/delete/     hapus satu rangkaian {scope, grade?, program?, subject?, effective_from}
- POST /api/rapor/conversion-rules/preview/    {steps, samples?} -> [{pure, official}] (tanpa menyimpan)
- POST /api/rapor/conversion-rules/recompute/  hitung ulang nilai resmi seluruh sekolah
- POST /api/rapor/official-grades/             {class_group, term, student, curriculum, official_score, reason}
                                               atau {..., clear: true}: nilai resmi manual / kembali ke aturan
Ubah aturan & nilai resmi manual: admin sekolah atau Waka Kurikulum.
"""

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.schools.context import require_school

from . import access, conversion
from .access import CurriculumWrite, RaporAccess
from .grade_views import GradeContext
from .models import ConversionKind, ConversionScope, ReportGrade


def form_options(school):
    return {
        "scopes": [{"value": v, "label": label} for v, label in ConversionScope.choices],
        "kinds": [{"value": v, "label": label} for v, label in ConversionKind.choices],
        "round_modes": [{"value": v, "label": label} for v, label in conversion.ROUND_MODES.items()],
        "grades": list(school.grades),
        "samples": conversion.PREVIEW_SAMPLES,
    }


class ConversionRulesView(APIView):
    permission_classes = [CurriculumWrite]

    def get(self, request):
        school = require_school(request)
        return Response({"rule_sets": conversion.rule_sets(school), **form_options(school)})

    def put(self, request):
        school = require_school(request)
        summary = conversion.save_rule_set(school, request.data, request.user)
        return Response({"rule_sets": conversion.rule_sets(school), "recompute": summary})


class ConversionRuleDeleteView(APIView):
    permission_classes = [CurriculumWrite]

    def post(self, request):
        school = require_school(request)
        summary = conversion.delete_rule_set(school, request.data, request.user)
        return Response({"rule_sets": conversion.rule_sets(school), "recompute": summary})


class ConversionPreviewView(APIView):
    """Pratinjau tidak menyimpan apa pun, jadi cukup akses rapor biasa."""

    permission_classes = [RaporAccess]

    def post(self, request):
        return Response({"rows": conversion.preview(request.data.get("steps"), request.data.get("samples"))})


class ConversionRecomputeView(APIView):
    permission_classes = [CurriculumWrite]

    def post(self, request):
        return Response(conversion.recompute(require_school(request)))


class OfficialGradeView(APIView):
    """Nilai resmi manual satu siswa-mapel. Hanya Waka Kurikulum / admin; rombel harus Draf."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = GradeContext(request, request.data)
        if not access.is_curriculum_lead(request.user, ctx.school):
            raise PermissionDenied("Nilai resmi hanya dapat diubah admin sekolah atau Waka Kurikulum.")
        curriculum = next((c for c in ctx.curricula if c.id == request.data.get("curriculum")), None)
        if curriculum is None:
            raise ValidationError({"curriculum": "Mapel tidak ada di struktur kurikulum rombel ini."})
        grade = get_object_or_404(
            ReportGrade.objects.select_related("student", "curriculum__subject", "class_group", "term"),
            school=ctx.school,
            term=ctx.term,
            curriculum=curriculum,
            student_id=request.data.get("student"),
        )
        if request.data.get("clear"):
            grade = conversion.clear_manual(grade, request.user, request.data.get("reason") or "")
        else:
            if grade.score is None:
                raise ValidationError({"detail": "Nilai murni masih kosong; isi nilainya dulu."})
            grade = conversion.set_manual(grade, request.data.get("official_score"), request.data.get("reason"),
                                          request.user)  # fmt: skip
        return Response(
            {"official_score": grade.official_score, "official_source": grade.official_source,
             "official_reason": grade.official_reason, "official_stale": grade.official_stale,
             "pure_score": grade.score}
        )  # fmt: skip
