"""Aturan Hak Akses: fitur admin apa saja yang dimiliki seorang guru di satu sekolah."""

from django.db import transaction
from django.db.models import Q

from apps.accounts.models import Role, User
from apps.monitoring.models import LeadershipAccess

from .models import ALL_TEACHERS, AccessChange, AccessGrant
from .modules import CODES, MODULES


def codes_of(grant):
    """Fitur satu baris hak akses, urut sesuai registry (kode yang sudah dihapus dari aplikasi diabaikan)."""
    return list(CODES) if grant.is_full else [code for code in CODES if code in grant.modules]


def modules_for(user, school):
    """Kode fitur admin milik guru ini: gabungan Semua Guru, jabatannya, dan akunnya. Peran lain: kosong
    (admin & Super Admin sudah punya semuanya dari perannya)."""
    if school is None or user.role != Role.TEACHER:
        return []
    positions = LeadershipAccess.objects.filter(school=school, user=user, is_active=True).values("position")
    grants = AccessGrant.objects.filter(school=school).filter(
        Q(user=user) | Q(user=None, position=ALL_TEACHERS) | Q(user=None, position__in=positions)
    )
    granted = {code for grant in grants for code in codes_of(grant)}
    return [code for code in CODES if code in granted]


def privileged_users():
    """Akun yang tidak boleh diubah guru ber-Mode Admin: admin, Super Admin, dan guru yang diberi hak akses
    khusus. Tanpa ini ia bisa mereset password mereka lalu memakai hak yang tidak diberikan kepadanya."""
    ids = set(AccessGrant.objects.filter(user__isnull=False).values_list("user_id", flat=True))
    for school_id, position in AccessGrant.objects.filter(user=None).values_list("school_id", "position"):
        ids |= set(
            LeadershipAccess.objects.filter(
                school_id=school_id, position=position, is_active=True
            ).values_list("user_id", flat=True)
        )
    return User.objects.filter(Q(pk__in=ids) | Q(role__in=[Role.ADMIN, Role.FOUNDATION]))


@transaction.atomic
def save_grant(school, changed_by, *, user=None, position="", modules=(), is_full=False):
    """Simpan ceklis satu jabatan / akun. Tanpa fitur sama sekali = barisnya dihapus (hak dicabut)."""
    target = {"school": school, "user": user, "position": position}
    codes = [] if is_full else [code for code in CODES if code in modules]
    if is_full or codes:
        grant, _ = AccessGrant.objects.update_or_create(
            **target, defaults={"modules": codes, "is_full": is_full}
        )
    else:
        AccessGrant.objects.filter(**target).delete()
        grant = None
    labels = [module.label for module in MODULES if module.code in codes]
    AccessChange.objects.create(
        school=school,
        target=user.full_name if user else dict(AccessGrant._meta.get_field("position").choices)[position],
        description="Sama dengan Admin" if is_full else ", ".join(labels) or "Dicabut",
        changed_by=changed_by,
    )
    return grant
