"""Mode Admin: guru yang diberi Hak Akses menjalankan fitur admin tanpa berganti akun.

Frontend mengirim header `X-Mode: admin`. Jika alamat yang dibuka termasuk fitur yang dicentang Super Admin, peran
user DI MEMORI menjadi admin selama satu permintaan itu saja, sehingga semua aturan admin yang sudah ada berlaku
apa adanya. Selain itu ia tetap guru biasa. Header palsu tidak berguna: ceklis diperiksa di database setiap kali,
jadi pencabutan langsung berlaku.

Admin sekolah yang dibatasi Super Admin (kolom Admin di Hak Akses) ditolak di alamat fitur yang tidak dicentang.
"""

from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.accounts.models import Role
from apps.schools.context import resolve_school

from .modules import CODES, closed_for_admin, runs_as_admin
from .services import modules_for

MODE_HEADER = "X-Mode"
API_PREFIX = "/api/"


def apply_access(request, user):
    borrowing = user.role == Role.TEACHER and request.headers.get(MODE_HEADER, "") == "admin"
    if not borrowing and user.role != Role.ADMIN:
        return
    try:
        school = resolve_school(request, user)
    except APIException:
        return  # sekolah tidak sah: view sendiri yang menolak dengan pesan yang tepat
    path = request.path_info.removeprefix(API_PREFIX)
    codes = modules_for(user, school)
    if borrowing:
        if runs_as_admin(codes, request.method, path):
            user.act_as_admin()
    elif school is not None and len(codes) < len(CODES):
        user.limited_access = True
        if closed_for_admin(codes, request.method, path):
            raise PermissionDenied("Fitur ini tidak dibuka untuk akun Anda. Hubungi Super Admin.")


class ModeJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            apply_access(request, result[0])
        return result
