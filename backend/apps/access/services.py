"""Aturan Hak Akses: fitur admin apa saja yang dimiliki guru / admin di satu sekolah."""

from django.db import transaction
from django.db.models import Q

from apps.accounts.models import Role, User
from apps.monitoring.models import LeadershipAccess

from .models import ALL_TEACHERS, SCHOOL_ADMIN, AccessChange, AccessGrant
from .modules import CODES, EXPLICIT_CODES, FULL_CODES, MODULES


def codes_of(grant):
    """Fitur satu baris hak akses, urut sesuai registry (kode yang sudah dihapus dari aplikasi diabaikan)."""
    granted = {*grant.modules, *(FULL_CODES if grant.is_full else ())}
    return [code for code in CODES if code in granted]


def modules_for(user, school):
    """Kode fitur admin milik guru / admin ini: gabungan kolom perannya (Semua Guru atau Admin), jabatannya, dan
    akunnya. Kolom Admin yang belum pernah diatur = semua fitur, kecuali yang sensitif. Peran lain: kosong."""
    if school is None or user.role not in (Role.TEACHER, Role.ADMIN):
        return []
    group = SCHOOL_ADMIN if user.role == Role.ADMIN else ALL_TEACHERS
    positions = LeadershipAccess.objects.filter(school=school, user=user, is_active=True).values("position")
    grants = list(
        AccessGrant.objects.filter(school=school).filter(
            Q(user=user) | Q(user=None, position=group) | Q(user=None, position__in=positions)
        )
    )
    if group == SCHOOL_ADMIN and not any(grant.position == SCHOOL_ADMIN for grant in grants):
        grants.append(AccessGrant(is_full=True))
    granted = {code for grant in grants for code in codes_of(grant)}
    return [code for code in CODES if code in granted]


def privileged_users():
    """Akun yang tidak boleh diubah guru ber-Mode Admin / admin yang dibatasi: admin, Super Admin, dan guru yang diberi hak akses
    khusus. Tanpa ini ia bisa mereset password mereka lalu memakai hak yang tidak diberikan kepadanya."""
    ids = set(AccessGrant.objects.filter(user__isnull=False).values_list("user_id", flat=True))
    for school_id, position in AccessGrant.objects.filter(user=None).values_list("school_id", "position"):
        ids |= set(
            LeadershipAccess.objects.filter(
                school_id=school_id, position=position, is_active=True
            ).values_list("user_id", flat=True)
        )
    return User.objects.filter(Q(pk__in=ids) | Q(role__in=[Role.ADMIN, Role.FOUNDATION]))


def impersonation_targets(school):
    """Akun yang boleh dimasuki pemegang fitur Masuk sebagai Pengguna (selain Super Admin): guru & siswa aktif
    sekolah ini. Pimpinan dan akun ber-hak akses tidak ikut, agar tidak ada yang mendapat hak lebih lewat akun orang.
    """
    leaders = LeadershipAccess.objects.filter(is_active=True).values("user")
    return (
        User.objects.filter(schools=school, is_active=True, role__in=[Role.TEACHER, Role.STUDENT])
        .exclude(pk__in=privileged_users().values("pk"))
        .exclude(pk__in=leaders)
    )


@transaction.atomic
def save_grant(school, changed_by, *, user=None, position="", modules=(), is_full=False):
    """Simpan ceklis satu jabatan / akun. Tanpa fitur sama sekali = barisnya dihapus (hak
    dicabut), kecuali kolom Admin: barisnya disimpan kosong karena tanpa baris berarti semua fitur."""
    target = {"school": school, "user": user, "position": position}
    codes = [code for code in (EXPLICIT_CODES if is_full else CODES) if code in modules]
    if is_full or codes or position == SCHOOL_ADMIN:
        grant, _ = AccessGrant.objects.update_or_create(
            **target, defaults={"modules": codes, "is_full": is_full}
        )
    else:
        AccessGrant.objects.filter(**target).delete()
        grant = None
    labels = ["Semua fitur admin"] if is_full else []
    labels += [module.label for module in MODULES if module.code in codes]
    AccessChange.objects.create(
        school=school,
        target=user.full_name if user else dict(AccessGrant._meta.get_field("position").choices)[position],
        description=", ".join(labels) or "Dicabut",
        changed_by=changed_by,
    )
    return grant
