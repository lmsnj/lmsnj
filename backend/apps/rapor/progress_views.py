"""API Dasbor Progres Rapor (RPT-J01..J03): /api/rapor/progress/ dan /api/rapor/progress/remind/."""

from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.views import impersonator_id
from apps.schools.context import require_school

from . import access, progress
from .access import RaporAccess
from .grade_views import resolve_term

MAX_RECIPIENTS = 200


def _context(request, data):
    school = require_school(request)
    if not access.sees_all_grades(request.user, school):
        raise PermissionDenied(
            "Dasbor progres rapor hanya untuk admin sekolah, Kepala Sekolah, dan Waka Kurikulum."
        )
    return school, resolve_term(school, data.get("term"))


class ProgressView(APIView):
    """GET ?term= : ringkasan, per rombel, per guru."""

    permission_classes = [RaporAccess]

    def get(self, request):
        school, term = _context(request, request.query_params)
        return Response(progress.build(school, term))


class ProgressRemindView(APIView):
    """POST {term, users: [id], message} : pengingat lewat Ruang Obrolan berisi rincian yang belum lengkap."""

    permission_classes = [RaporAccess]

    def post(self, request):
        school, term = _context(request, request.data)
        if impersonator_id(request):
            raise PermissionDenied("Saat masuk sebagai pengguna lain, pesan tidak bisa dikirim.")
        users = request.data.get("users")
        if not isinstance(users, list) or not users or not all(isinstance(u, int) for u in users):
            raise ValidationError({"users": "Pilih minimal satu guru."})
        if len(users) > MAX_RECIPIENTS:
            raise ValidationError({"users": f"Maksimal {MAX_RECIPIENTS} penerima sekali kirim."})
        message = (request.data.get("message") or "").strip() or progress.DEFAULT_MESSAGE
        if len(message) > 1000:
            raise ValidationError({"message": "Pesan maksimal 1000 karakter."})
        data = progress.build(school, term)
        return Response(progress.remind(request.user, data, users, message))
