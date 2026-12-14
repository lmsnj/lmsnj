"""Panitia ujian: siapa yang boleh memakai menu panitia (Jadwal Ujian, Rekap Soal Guru, Rekap Peserta
Ujian) dan mengawasi semua asesmen sekolah.

Aturan: admin sekolah & Super Admin selalu panitia; guru hanya jika terdaftar di ExamCommittee sekolah
aktif (dipilih admin). Siswa tidak pernah. Daftar panitia hanya diubah admin.
"""

from rest_framework.permissions import BasePermission

from apps.accounts.models import Role
from apps.schools.context import active_school

from .models import ExamCommittee


def is_committee(user, school):
    if not (user and user.is_authenticated) or school is None:
        return False
    if user.is_admin_role:
        return True
    return user.role == Role.TEACHER and ExamCommittee.objects.filter(school=school, user=user).exists()


def request_is_committee(request):
    """Disimpan di request agar pengecekan berulang (mis. per asesmen di serializer) cukup satu query."""
    if not hasattr(request, "_exam_committee"):
        request._exam_committee = is_committee(request.user, active_school(request))
    return request._exam_committee


def acts_as_teacher(request):
    """Guru biasa (bukan panitia): kena aturan guru seperti kunci jadwal panitia & larangan menerbitkan."""
    return bool(request and request.user.role == Role.TEACHER and not request_is_committee(request))


class IsExamCommittee(BasePermission):
    message = "Menu ini khusus panitia ujian. Minta admin menambahkan Anda sebagai panitia."

    def has_permission(self, request, view):
        return request_is_committee(request)
