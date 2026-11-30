"""Pencatat aktivitas (log_aktivitas): lapisan tambahan yang HANYA menulis log.

Middleware memeriksa request yang sudah selesai; jika alamatnya ada di `RULES` dan berhasil (2xx),
satu baris ActivityLog ditulis. Respons endpoint lama tidak diubah sedikit pun, dan kesalahan saat
mencatat tidak pernah menggagalkan request (hanya ditulis ke log server).

Log hanya ditulis jika fitur `monitoring` menyala di sekolah itu, jadi mematikan fitur =
LMS persis seperti sebelumnya. Aksi yang sama pada objek yang sama dalam `REPEAT_MINUTES` menit
cukup dicatat sekali (mis. pemindaian Kuis QR yang dikirim berkali-kali).
"""

import logging
import re
from datetime import timedelta

from django.utils import timezone

from apps.school_settings.services import feature_enabled
from apps.schools.context import active_school, school_from_code

from .models import ActivityAction, ActivityLog

logger = logging.getLogger(__name__)
REPEAT_MINUTES = 10
FEATURE = "monitoring"


def _material(pk):
    from apps.materials.models import Material

    return Material.objects.select_related("teaching_assignment").filter(pk=pk).first()


def _material_item(pk):
    from apps.materials.models import MaterialItem

    item = MaterialItem.objects.select_related("material__teaching_assignment").filter(pk=pk).first()
    return item.material if item else None


def _grade_activity(pk):
    from apps.grading.models import GradeActivity

    return GradeActivity.objects.select_related("teaching_assignment").filter(pk=pk).first()


def _qr_session(pk):
    from apps.qr_quiz.models import QuizSession

    return QuizSession.objects.select_related("teaching_assignment").filter(pk=pk).first()


# (method, pola alamat, aksi, jenis objek, pencari objek ber-teaching_assignment)
RULES = [
    ("POST", r"^/api/materials/(\d+)/open/$", ActivityAction.OPEN_MATERIAL, "material", _material),
    ("POST", r"^/api/material-items/(\d+)/open/$", ActivityAction.OPEN_MATERIAL, "material", _material_item),
    (
        "PUT",
        r"^/api/grade-activities/(\d+)/scores/$",
        ActivityAction.DIRECT_GRADING,
        "grade_activity",
        _grade_activity,
    ),
    ("POST", r"^/api/qr-quiz/sessions/(\d+)/scans/$", ActivityAction.QR_QUIZ, "qr_quiz", _qr_session),
    ("POST", r"^/api/qr-quiz/sessions/(\d+)/control/$", ActivityAction.QR_QUIZ, "qr_quiz", _qr_session),
]
RULES = [(method, re.compile(pattern), *rest) for method, pattern, *rest in RULES]
LOGIN_PATH = "/api/auth/login/"


def record(user, school, action, obj=None, object_type=""):
    """Tulis satu log (dipakai middleware & endpoint presentasi). `obj` boleh punya
    `teaching_assignment` agar kelas & mapel ikut tercatat. Mengembalikan log atau None."""
    object_id = getattr(obj, "pk", None)
    since = timezone.now() - timedelta(minutes=REPEAT_MINUTES)
    recent = ActivityLog.objects.filter(
        user=user, school=school, action=action, object_id=object_id, created_at__gte=since
    )
    if recent.exists():
        return None
    assignment = getattr(obj, "teaching_assignment", None)
    return ActivityLog.objects.create(
        school=school,
        user=user,
        role=user.role,
        action=action,
        object_type=object_type if obj is not None else "",
        object_id=object_id,
        classroom_id=getattr(assignment, "classroom_id", None),
        subject_id=getattr(assignment, "subject_id", None),
    )


def _log_login(request, response):
    from apps.accounts.models import User

    user_id = (getattr(response, "data", None) or {}).get("user", {}).get("id")
    user = User.objects.filter(pk=user_id).first()
    if user is None:
        return
    school = school_from_code(request)
    if school is not None:
        if feature_enabled(school, FEATURE):
            record(user, school, ActivityAction.LOGIN)
        return
    # Tanpa alamat sekolah: login berlaku untuk semua sekolah akun itu (school kosong).
    if any(feature_enabled(s, FEATURE) for s in user.schools.filter(is_active=True)):
        record(user, None, ActivityAction.LOGIN)


def _log_rule(request, match, action, object_type, find):
    user = request.user
    # DRF menempelkan user hasil autentikasi JWT ke request Django, jadi terbaca di sini.
    if not (user and user.is_authenticated):
        return
    school = active_school(request)
    if school is None or not feature_enabled(school, FEATURE):
        return
    obj = find(int(match.group(1)))
    assignment = getattr(obj, "teaching_assignment", None)
    if assignment is not None and assignment.classroom.school_id != school.pk:
        return
    record(user, school, action, obj, object_type)


def log_request(request, response):
    if not 200 <= response.status_code < 300:
        return
    path = request.path_info
    if request.method == "POST" and path == LOGIN_PATH:
        _log_login(request, response)
        return
    for method, pattern, action, object_type, find in RULES:
        if request.method != method:
            continue
        match = pattern.match(path)
        if match:
            _log_rule(request, match, action, object_type, find)
            return


class ActivityLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.method in ("POST", "PUT", "PATCH") and request.path_info.startswith("/api/"):
            try:
                log_request(request, response)
            except Exception:  # noqa: BLE001 - pencatatan tidak boleh menggagalkan request
                logger.exception("Gagal mencatat aktivitas untuk %s", request.path_info)
        return response
