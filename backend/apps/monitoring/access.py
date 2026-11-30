"""Siapa yang boleh membuka Monitoring.

Aturan: fitur `monitoring` menyala di sekolah aktif DAN jabatan pengguna ada di pengaturan
monitoring.jabatan_akses. Jabatan: Super Admin (peran), Admin Sekolah (peran), atau jabatan pimpinan
dari tabel LeadershipAccess (akun guru tetap guru). Siswa tidak pernah boleh.
"""

from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from apps.accounts.models import Role
from apps.school_settings.services import feature_enabled, get_setting
from apps.schools.context import active_school

from .models import LeadershipAccess

SUPERADMIN = "superadmin"
SCHOOL_ADMIN = "admin_sekolah"
POSITIONS_KEY = "monitoring.jabatan_akses"


def positions_of(user, school):
    """Semua jabatan pengguna di sekolah ini (urutan: peran dulu, lalu jabatan pimpinan)."""
    if school is None or not user.is_authenticated or user.role == Role.STUDENT:
        return []
    positions = []
    if user.role == Role.FOUNDATION:
        positions.append(SUPERADMIN)
    elif user.role == Role.ADMIN:
        positions.append(SCHOOL_ADMIN)
    positions += list(
        LeadershipAccess.objects.filter(school=school, user=user, is_active=True).values_list(
            "position", flat=True
        )
    )
    return positions


def access_for(user, school):
    """{"allowed", "feature", "position"}: dipakai menu frontend & permission."""
    feature = school is not None and feature_enabled(school, "monitoring")
    if not feature:
        return {"allowed": False, "feature": False, "position": None}
    allowed_positions = get_setting(school, POSITIONS_KEY)
    position = next((p for p in positions_of(user, school) if p in allowed_positions), None)
    return {"allowed": position is not None, "feature": True, "position": position}


class CanMonitor(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        school = active_school(request)
        access = access_for(user, school)
        if not access["feature"]:
            raise PermissionDenied("Fitur Monitoring belum dinyalakan di sekolah ini.")
        if not access["allowed"]:
            raise PermissionDenied("Monitoring hanya untuk pimpinan sekolah yang diberi akses.")
        return True
