"""Mode Admin: guru yang diberi Hak Akses menjalankan fitur admin tanpa berganti akun.

Frontend mengirim header `X-Mode: admin`. Jika alamat yang dibuka termasuk fitur yang dicentang Super Admin, peran
user DI MEMORI menjadi admin selama satu permintaan itu saja, sehingga semua aturan admin yang sudah ada berlaku
apa adanya. Selain itu ia tetap guru biasa. Header palsu tidak berguna: ceklis diperiksa di database setiap kali,
jadi pencabutan langsung berlaku.
"""

from rest_framework.exceptions import APIException
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.accounts.models import Role
from apps.schools.context import resolve_school

from .modules import runs_as_admin
from .services import modules_for

MODE_HEADER = "X-Mode"
API_PREFIX = "/api/"


def apply_admin_mode(request, user):
    if request.headers.get(MODE_HEADER, "") != "admin" or user.role != Role.TEACHER:
        return
    try:
        school = resolve_school(request, user)
    except APIException:
        return  # sekolah tidak sah: view sendiri yang menolak dengan pesan yang tepat
    path = request.path_info.removeprefix(API_PREFIX)
    if runs_as_admin(modules_for(user, school), request.method, path):
        user.act_as_admin()


class ModeJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            apply_admin_mode(request, result[0])
        return result
