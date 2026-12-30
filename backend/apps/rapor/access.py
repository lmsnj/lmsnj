"""Siapa boleh melakukan apa di modul Rapor (docs/PRD-rapor.md bagian "Pengguna dan peran").

- Operator = admin sekolah & Super Admin: semua.
- Waka Kurikulum & Kepala Sekolah = jabatan LeadershipAccess yang SUDAH ADA (dibaca saja, tabel tidak
  diubah). Waka Kurikulum boleh mengatur kurikulum, predikat, bank deskripsi; keduanya melihat nilai &
  leger semua rombel.
- Guru mapel = guru pengampu mapel itu di kelas LMS rombelnya; guru di struktur kurikulum hanya jika kelas itu belum
  punya pengampu (`owners_of`).
- Wali kelas = wali di rombel rapor. Data pribadi siswa hanya untuk operator & wali kelas.
- Seluruh modul hanya terbuka jika fitur `rapor` menyala di sekolah aktif.
"""

from collections import defaultdict

from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.academics.models import TeachingAssignment
from apps.accounts.models import ADMIN_ROLES, Role
from apps.monitoring.models import LeadershipAccess
from apps.school_settings.services import feature_enabled
from apps.schools.context import require_school

from .models import ClassGroup

FEATURE = "rapor"
HEADMASTER = "kepala_sekolah"
CURRICULUM = "waka_kurikulum"


def is_operator(user):
    return user.role in ADMIN_ROLES


def positions_of(user, school):
    return set(
        LeadershipAccess.objects.filter(school=school, user=user, is_active=True).values_list(
            "position", flat=True
        )
    )


def is_curriculum_lead(user, school):
    return is_operator(user) or CURRICULUM in positions_of(user, school)


def sees_all_grades(user, school):
    """Operator, Kepala Sekolah, Waka Kurikulum: lihat nilai & leger semua rombel."""
    return is_operator(user) or bool(positions_of(user, school) & {HEADMASTER, CURRICULUM})


def class_teachers(classroom_ids):
    """{(id kelas LMS, id mapel): [guru pengampu aktif]}."""
    result = defaultdict(list)
    assignments = TeachingAssignment.objects.filter(
        classroom_id__in=[pk for pk in classroom_ids if pk], teacher__is_active=True
    ).select_related("teacher")
    for item in assignments.order_by("teacher__full_name", "id"):
        result[(item.classroom_id, item.subject_id)].append(item.teacher)
    return result


def owners_of(class_group, curriculum, teachers):
    """Guru yang mengisi nilai mapel ini di rombel ini (RPT-C10). `teachers` = hasil `class_teachers`.

    Pengampu di kelas LMS didahulukan: struktur kurikulum berlaku per jurusan, jadi gurunya belum tentu mengajar di
    semua kelas paralel, padahal nilai beberapa guru dirata-rata. Guru struktur dipakai jika kelas tanpa pengampu.
    """
    found = teachers.get((class_group.classroom_id, curriculum.subject_id))
    return found or ([curriculum.teacher] if curriculum.teacher_id else [])


def teaches(user, class_group, curriculum):
    return user in owners_of(class_group, curriculum, class_teachers([class_group.classroom_id]))


def can_edit_grade(user, class_group, curriculum):
    return is_operator(user) or (user.role == Role.TEACHER and teaches(user, class_group, curriculum))


def can_view_class_group(user, school, class_group):
    """Leger & seluruh nilai rombel: pimpinan, operator, wali kelasnya."""
    return sees_all_grades(user, school) or class_group.homeroom_teacher_id == user.id


def visible_class_groups(user, school, queryset):
    """Daftar rombel (Buku Induk, Pengaturan > Rombel): guru hanya rombel perwaliannya (tahun mana pun). Guru mapel
    memilih rombel yang ia ajar lewat /grades/class-groups/."""
    return queryset if sees_all_grades(user, school) else queryset.filter(homeroom_teacher=user)


def can_edit_homeroom(user, class_group):
    """Data wali kelas (kokurikuler, ekskul, ketidakhadiran, catatan): wali kelasnya, atau operator."""
    return is_operator(user) or class_group.homeroom_teacher_id == user.id


def is_homeroom(user, school):
    """Wali kelas rombel rapor (tahun ajaran mana pun)."""
    return ClassGroup.objects.filter(school=school, homeroom_teacher=user).exists()


def access_for(user, school):
    """Untuk menu frontend: {feature, allowed, operator, curriculum, all_grades, homeroom}."""
    feature = school is not None and feature_enabled(school, FEATURE)
    allowed = feature and user.is_authenticated and user.role != Role.STUDENT
    return {
        "feature": feature,
        "allowed": allowed,
        "operator": allowed and is_operator(user),
        "curriculum": allowed and is_curriculum_lead(user, school),
        "all_grades": allowed and sees_all_grades(user, school),
        "homeroom": allowed and is_homeroom(user, school),
    }


class RaporAccess(BasePermission):
    """Dasar semua endpoint /api/rapor/: login, bukan siswa, sekolah aktif, fitur `rapor` menyala."""

    message = "Modul Rapor belum diaktifkan untuk sekolah ini."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated) or user.role == Role.STUDENT:
            raise PermissionDenied("Anda tidak memiliki akses ke modul Rapor.")
        school = require_school(request)
        return feature_enabled(school, FEATURE)


class OperatorWrite(RaporAccess):
    """Baca: semua staf. Tulis: operator (admin sekolah / Super Admin)."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in SAFE_METHODS or is_operator(request.user):
            return True
        raise PermissionDenied("Hanya admin sekolah yang dapat mengubah data ini.")


class CurriculumWrite(RaporAccess):
    """Baca: semua staf. Tulis: operator atau Waka Kurikulum."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in SAFE_METHODS or is_curriculum_lead(request.user, require_school(request)):
            return True
        raise PermissionDenied("Hanya admin sekolah atau Waka Kurikulum yang dapat mengubah data ini.")
