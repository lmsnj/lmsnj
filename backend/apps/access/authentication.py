"""Mode Admin: guru yang diberi Hak Akses menjalankan fitur admin tanpa berganti akun.

Frontend mengirim header `X-Mode: admin`. Jika alamat yang dibuka termasuk fitur yang dicentang Super Admin, peran
user DI MEMORI menjadi admin selama satu permintaan itu saja, sehingga semua aturan admin yang sudah ada berlaku
apa adanya. Selain itu ia tetap guru biasa. Header palsu tidak berguna: ceklis diperiksa di database setiap kali,
jadi pencabutan langsung berlaku.

Admin sekolah yang dibatasi Super Admin (kolom Admin di Hak Akses) ditolak di alamat fitur yang tidak dicentang.

"Masuk sebagai Pengguna" oleh selain Super Admin: token membawa klaim sekolah (`IMPERSONATION_SCHOOL_CLAIM`). Selama itu akun
yang dimasuki terkunci di sekolah tersebut, tanpa Mode Admin, dan berhenti begitu haknya dicabut.
"""

from rest_framework.exceptions import APIException, AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.accounts.models import Role, User
from apps.schools.context import resolve_school

from .modules import closed_for_admin, is_full_access, runs_as_admin
from .services import modules_for

MODE_HEADER = "X-Mode"
API_PREFIX = "/api/"
IMPERSONATE = "masuk_sebagai"
IMPERSONATION_SCHOOL_CLAIM = "impersonation_school"


def check_impersonation(token, user, school_id):
    """Setiap permintaan: pemilik asli masih aktif dan masih punya haknya, dan akun ini belum naik menjadi admin."""
    owner = User.objects.filter(pk=token.get("impersonator"), is_active=True).first()
    school = owner and owner.schools.filter(pk=school_id, is_active=True).first()
    if (
        school is None
        or IMPERSONATE not in modules_for(owner, school)
        or user.role not in (Role.TEACHER, Role.STUDENT)
    ):
        raise AuthenticationFailed("Hak masuk sebagai pengguna sudah dicabut. Kembali ke akun Anda.")
    user.locked_school_id = school.pk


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
    user.access_codes = codes
    if borrowing:
        if runs_as_admin(codes, request.method, path):
            user.act_as_admin()
    elif school is not None and not is_full_access(codes):
        user.limited_access = True
        if closed_for_admin(codes, request.method, path):
            raise PermissionDenied("Fitur ini tidak dibuka untuk akun Anda. Hubungi Super Admin.")


class ModeJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            user, token = result
            school_id = token.get(IMPERSONATION_SCHOOL_CLAIM)
            if school_id:
                check_impersonation(token, user, school_id)
            else:
                apply_access(request, user)
        return result
