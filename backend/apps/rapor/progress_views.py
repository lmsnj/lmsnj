"""API Dasbor Progres Rapor (RPT-J01..J03): /api/rapor/progress/ dan /api/rapor/progress/remind/.

Pengumpulan Nilai (RPT-J05): /api/rapor/collection/ dan /api/rapor/collection/remind/.
Progres Wali Kelas (RPT-J06): /api/rapor/homeroom-progress/ dan /api/rapor/homeroom-progress/remind/."""

from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.views import impersonator_id
from apps.schools.context import require_school

from . import access, collection, homeroom_progress, progress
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


class CollectionView(APIView):
    """GET ?term= : guru yang sudah / belum mengumpulkan nilai, per mapel-kelas."""

    permission_classes = [RaporAccess]

    def get(self, request):
        school, term = _context(request, request.query_params)
        return Response(collection.build(school, term))


class HomeroomProgressView(APIView):
    """GET ?term= : isian wali kelas per rombel. Pimpinan & admin semua rombel; wali kelas hanya rombelnya."""

    permission_classes = [RaporAccess]

    def get(self, request):
        school = require_school(request)
        term = resolve_term(school, request.query_params.get("term"))
        if access.sees_all_grades(request.user, school):
            return Response(homeroom_progress.build(school, term))
        if not access.is_homeroom(request.user, school):
            raise PermissionDenied("Progres wali kelas hanya untuk wali kelas, pimpinan, dan admin sekolah.")
        return Response(homeroom_progress.build(school, term, teacher=request.user))


class ProgressRemindView(APIView):
    """POST {term, users: [id], message} : pengingat lewat Ruang Obrolan berisi rincian yang belum lengkap."""

    permission_classes = [RaporAccess]
    default_message = progress.DEFAULT_MESSAGE

    def post(self, request):
        school, term = _context(request, request.data)
        if impersonator_id(request):
            raise PermissionDenied("Saat masuk sebagai pengguna lain, pesan tidak bisa dikirim.")
        users = request.data.get("users")
        if not isinstance(users, list) or not users or not all(isinstance(u, int) for u in users):
            raise ValidationError({"users": "Pilih minimal satu guru."})
        if len(users) > MAX_RECIPIENTS:
            raise ValidationError({"users": f"Maksimal {MAX_RECIPIENTS} penerima sekali kirim."})
        message = (request.data.get("message") or "").strip() or self.default_message
        if len(message) > 1000:
            raise ValidationError({"message": "Pesan maksimal 1000 karakter."})
        return Response(progress.remind(request.user, users, message, self.lines_for(school, term)))

    def lines_for(self, school, term):
        data = progress.build(school, term)
        return lambda user_id: progress.details_for(data, user_id)


class CollectionRemindView(ProgressRemindView):
    """POST {term, users, message, grades?: ["X"]} : pengingat khusus nilai yang belum dikumpulkan."""

    default_message = collection.DEFAULT_MESSAGE

    source = collection

    def lines_for(self, school, term):
        names = self.request.data.get("grades")
        if names is not None and not (isinstance(names, list) and all(isinstance(n, str) for n in names)):
            raise ValidationError({"grades": "Tingkat tidak dikenal."})
        data = self.source.build(school, term)
        return lambda user_id: self.source.details_for(data, user_id, names)


class HomeroomProgressRemindView(CollectionRemindView):
    """POST {term, users, message, grades?} : pengingat isian wali kelas yang belum lengkap."""

    default_message = homeroom_progress.DEFAULT_MESSAGE
    source = homeroom_progress
