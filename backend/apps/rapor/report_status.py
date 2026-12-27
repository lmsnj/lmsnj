"""Alur finalisasi rapor rombel (RPT-G01, H02, H03): Draf -> Diajukan (wali kelas) -> Final (divalidasi Waka
Kurikulum, terkunci). Diajukan bisa dikembalikan dengan catatan; Final hanya bisa dibuka admin. Semua langkah
dicatat di rpt_audit_log."""

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from . import access, conversion, locks, validation
from .models import AuditLog, ReportState


def log(
    user, class_group, term, action, old=None, new=None, note="", table="rpt_report_status", record_id=None
):
    return AuditLog.objects.create(
        school=class_group.school, user=user, action=action, table=table, record_id=record_id,
        class_group=class_group, term=term, old_value=old, new_value=new, note=note,
    )  # fmt: skip


def permissions(user, class_group):
    school = class_group.school
    homeroom = access.can_edit_homeroom(user, class_group)
    lead = access.is_curriculum_lead(user, school)
    return {
        "submit": homeroom,
        "return": lead,
        "validate": lead,
        "unlock": access.is_operator(user),
        "release": lead,
    }


def _change(status, user, action, state, note="", **fields):
    old = status.state
    status.state = state
    for name, value in fields.items():
        setattr(status, name, value)
    status.save()
    if state == ReportState.DRAFT:
        # aturan konversi yang berubah selama rapor terkunci baru diterapkan sekarang (RPT-I02)
        conversion.recompute(status.class_group.school, status.class_group, status.term)
    log(
        user,
        status.class_group,
        status.term,
        action,
        {"state": old},
        {"state": state},
        note,
        record_id=status.id,
    )
    return status


def _blockers(issues):
    return [i for i in issues if i["level"] == validation.BLOCKER]


@transaction.atomic
def submit(user, class_group, term):
    if not permissions(user, class_group)["submit"]:
        raise PermissionDenied("Hanya wali kelas rombel ini yang dapat mengajukan rapor.")
    status = locks.status_of(class_group, term)
    if status.state != ReportState.DRAFT:
        raise ValidationError({"detail": "Rapor hanya bisa diajukan dari status Draf."})
    if _blockers(validation.check(class_group, term)):
        raise ValidationError({"detail": "Masih ada masalah yang harus diperbaiki sebelum diajukan."})
    return _change(status, user, "submit", ReportState.SUBMITTED, submitted_by=user, submitted_at=timezone.now(),
                   return_note="")  # fmt: skip


@transaction.atomic
def send_back(user, class_group, term, note):
    if not permissions(user, class_group)["return"]:
        raise PermissionDenied("Hanya Waka Kurikulum atau admin yang dapat mengembalikan rapor.")
    status = locks.status_of(class_group, term)
    if status.state != ReportState.SUBMITTED:
        raise ValidationError({"detail": "Hanya rapor berstatus Diajukan yang bisa dikembalikan."})
    note = (note or "").strip()
    if not note:
        raise ValidationError({"note": "Tulis catatan untuk wali kelas."})
    return _change(status, user, "return", ReportState.DRAFT, note, return_note=note)


@transaction.atomic
def validate(user, class_group, term, confirmed):
    """Validasi & kunci. Semua peringatan yang ada saat ini harus ada di `confirmed` (kode peringatan)."""
    if not permissions(user, class_group)["validate"]:
        raise PermissionDenied("Hanya Waka Kurikulum atau admin yang dapat memvalidasi rapor.")
    status = locks.status_of(class_group, term)
    if status.state != ReportState.SUBMITTED:
        raise ValidationError({"detail": "Rapor harus diajukan wali kelas sebelum divalidasi."})
    issues = validation.check(class_group, term)
    if _blockers(issues):
        raise ValidationError(
            {"detail": "Masih ada masalah yang harus diperbaiki; rapor tidak bisa dikunci."}
        )
    warnings = [i["code"] for i in issues if i["level"] == validation.WARNING]
    unconfirmed = set(warnings) - set(confirmed or [])
    if unconfirmed:
        raise ValidationError(
            {
                "confirmed": f"{len(unconfirmed)} peringatan belum dikonfirmasi (data mungkin berubah, muat ulang)."
            }
        )
    status = _change(status, user, "validate", ReportState.FINAL, validated_by=user, validated_at=timezone.now(),
                     confirmed_warnings=warnings)  # fmt: skip
    if warnings:
        log(user, class_group, term, "confirm_warnings", new={"warnings": warnings}, record_id=status.id)
    return status


@transaction.atomic
def unlock(user, class_group, term, note):
    if not permissions(user, class_group)["unlock"]:
        raise PermissionDenied("Hanya admin yang dapat membuka kunci rapor.")
    status = locks.status_of(class_group, term)
    if status.state != ReportState.FINAL:
        raise ValidationError({"detail": "Hanya rapor Final yang bisa dibuka kuncinya."})
    note = (note or "").strip()
    if not note:
        raise ValidationError({"note": "Tulis alasan membuka kunci."})
    # rilis ikut ditarik: rapor yang dibuka kuncinya bisa berubah, siswa baru melihatnya lagi setelah dirilis ulang
    return _change(status, user, "unlock", ReportState.DRAFT, note, return_note=note, confirmed_warnings=[],
                   released_at=None, released_by=None)  # fmt: skip


@transaction.atomic
def set_released(user, class_group, term, released):
    """Rilis / tarik rapor Final ke akun siswa (RPT-G04). Hanya admin & Waka Kurikulum; tercatat di log."""
    if not permissions(user, class_group)["release"]:
        raise PermissionDenied("Hanya Waka Kurikulum atau admin yang dapat merilis rapor ke siswa.")
    status = locks.status_of(class_group, term)
    if released and status.state != ReportState.FINAL:
        raise ValidationError({"detail": "Rapor harus Final sebelum dirilis ke siswa."})
    if bool(status.released_at) == released:
        raise ValidationError({"detail": "Rapor sudah dirilis." if released else "Rapor belum dirilis."})
    status.released_at, status.released_by = (timezone.now(), user) if released else (None, None)
    status.save()  # rapor arsip belum punya baris status, jadi bisa berupa baris baru
    log(user, class_group, term, "release" if released else "withdraw", record_id=status.id)
    return status
