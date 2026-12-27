"""API status & validasi rapor rombel (RPT-G01, H01..H03): /api/rapor/report-status/..."""

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.schools.context import require_school

from . import (
    access,
    conversion,
    documents,
    grades,
    locks,
    printing,
    report_print,
    report_status,
    signatures,
    validation,
)
from .access import RaporAccess
from .grade_views import resolve_term
from .models import AuditLog, ClassGroup, GradeHistory, ReportStatus

ACTIONS = {
    "submit": "Diajukan wali kelas",
    "return": "Dikembalikan ke wali kelas",
    "validate": "Divalidasi & dikunci",
    "confirm_warnings": "Peringatan dikonfirmasi",
    "unlock": "Kunci dibuka admin",
    "remedial": "Nilai diganti remedial",
    "release": "Dirilis ke akun siswa",
    "withdraw": "Rilis ke siswa ditarik",
}


def context(request, data):
    school = require_school(request)
    group = get_object_or_404(
        ClassGroup.objects.select_related("program", "school", "homeroom_teacher"), school=school,
        pk=data.get("class_group"),
    )  # fmt: skip
    if not access.can_view_class_group(request.user, school, group):
        raise PermissionDenied("Status rapor hanya untuk wali kelas rombel ini dan pengelola rapor.")
    term = resolve_term(school, data.get("term"))
    if term.academic_year != group.academic_year:
        raise ValidationError({"term": "Semester harus pada tahun ajaran rombel ini."})
    return group, term


def person(user):
    return user.full_name if user else ""


GRADE_CHANGE_LIMIT = 300


def grade_changes(group, term):
    """Perubahan nilai rombel-semester (RPT-G05): siapa, kapan, nilai lama -> baru. Terbaru dulu."""
    entries = (
        GradeHistory.objects.filter(grade__class_group=group, grade__term=term)
        .select_related("grade__student", "grade__curriculum__subject", "changed_by")
        .order_by("-changed_at", "-id")
    )
    total = entries.count()
    rows = [
        {"id": e.id, "student": e.grade.student.full_name, "subject": e.grade.curriculum.subject.name,
         "old_score": e.old_score, "new_score": e.new_score, "reason": e.reason,
         "reason_label": grades.CHANGE_REASONS.get(e.reason, e.reason), "note": e.note,
         "user": person(e.changed_by), "changed_at": e.changed_at}
        for e in entries[:GRADE_CHANGE_LIMIT]
    ]  # fmt: skip
    return {"total": total, "rows": rows}


def status_payload(user, group, term):
    status = locks.status_of(group, term)
    issues = validation.check(group, term)
    allowed = report_status.permissions(user, group)
    summary = validation.summarize(issues)
    logs = AuditLog.objects.filter(class_group=group, term=term).select_related("user")[:30]
    return {
        "class_group": {"id": group.id, "name": group.name,
                        "homeroom_teacher_name": person(group.homeroom_teacher)},
        "term": {"id": term.id, "academic_year": term.academic_year, "semester": term.semester},
        "state": status.state,
        "state_label": status.get_state_display(),
        "submitted_by": person(status.submitted_by), "submitted_at": status.submitted_at,
        "validated_by": person(status.validated_by), "validated_at": status.validated_at,
        "return_note": status.return_note,
        "released_by": person(status.released_by), "released_at": status.released_at,
        "summary": summary,
        "issues": issues,
        "can": {
            "submit": allowed["submit"] and status.state == "draft" and not summary["blockers"],
            "return": allowed["return"] and status.state == "submitted",
            "validate": allowed["validate"] and status.state == "submitted" and not summary["blockers"],
            "unlock": allowed["unlock"] and status.state == "final",
            "release": allowed["release"] and status.state == "final" and not status.released_at,
            "withdraw": allowed["release"] and bool(status.released_at),
        },
        "roles": allowed,
        "grade_changes": grade_changes(group, term),
        "history": [
            {"id": entry.id, "action": entry.action, "action_label": ACTIONS.get(entry.action, entry.action),
             "user": person(entry.user), "note": entry.note, "created_at": entry.created_at}
            for entry in logs
        ],
    }  # fmt: skip


class ReportStatusView(APIView):
    """GET ?class_group=&term= : status + hasil validasi + riwayat.
    POST {class_group, term, action: submit|return|validate|unlock|release|withdraw, note?, confirmed?}"""

    permission_classes = [RaporAccess]

    def get(self, request):
        group, term = context(request, request.query_params)
        return Response(status_payload(request.user, group, term))

    def post(self, request):
        group, term = context(request, request.data)
        action = request.data.get("action")
        if action == "submit":
            report_status.submit(request.user, group, term)
        elif action == "return":
            report_status.send_back(request.user, group, term, request.data.get("note"))
        elif action == "validate":
            report_status.validate(request.user, group, term, request.data.get("confirmed") or [])
        elif action == "unlock":
            report_status.unlock(request.user, group, term, request.data.get("note"))
        elif action in ("release", "withdraw"):
            report_status.set_released(request.user, group, term, action == "release")
        else:
            raise ValidationError({"action": "Aksi tidak dikenal."})
        return Response(status_payload(request.user, group, term))


class ReportStatusListView(APIView):
    """GET ?term= : ringkasan status semua rombel yang boleh dibuka (untuk Waka Kurikulum / admin)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        school = require_school(request)
        term = resolve_term(school, request.query_params.get("term"))
        statuses = {s.class_group_id: s for s in ReportStatus.objects.filter(term=term)}
        states = locks.state_map(term=term)
        rows = []
        for group in ClassGroup.objects.filter(
            school=school, academic_year=term.academic_year
        ).select_related("homeroom_teacher", "program"):
            if not access.can_view_class_group(request.user, school, group):
                continue
            status = statuses.get(group.id)
            summary = validation.summarize(validation.check(group, term))
            rows.append(
                {"id": group.id, "name": group.name, "grade": group.grade,
                 "homeroom_teacher_name": person(group.homeroom_teacher),
                 "members": len(grades.members_of(group, term)),
                 "state": states.get((group.id, term.id), "draft"),
                 "submitted_at": status.submitted_at if status else None,
                 "validated_at": status.validated_at if status else None,
                 "released_at": status.released_at if status else None, **summary}
            )  # fmt: skip
        return Response(
            {"term": term.id, "class_groups": sorted(rows, key=lambda r: (r["grade"], r["name"]))}
        )


class ReportPrintView(APIView):
    """GET ?class_group=&term=&student= : data cetak Rapor Semester (satu siswa atau semua anggota rombel).
    `final` = false -> halaman cetak memberi tanda DRAF (cetak resmi hanya setelah Final). Rapor Final mendapat
    `verification` per siswa (kode verifikasi, dibuat saat pertama dicetak)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        group, term = context(request, request.query_params)
        student = request.query_params.get("student")
        version = conversion.clean_version(request.query_params.get("versi"))
        data = report_print.build(group, term, [student] if student else None, version)
        # pilihan siswa di halaman cetak; khusus staf, halaman Rapor Saya tidak menerima nama teman sekelas
        data["roster"] = [
            {"id": m.student_id, "full_name": m.student.full_name} for m in grades.members_of(group, term)
        ]
        if version == conversion.VERSION_PURE or request.query_params.get("pratinjau"):
            # versi murni = dokumen internal, pratinjau = dibaca di layar: tanpa kode/QR verifikasi (RPT-I04, B07)
            return Response(data)
        # rapor Final = dokumen resmi: diberi kode verifikasi (RPT-G04)
        documents.attach(data, "rapor", group, term, request.user)
        return Response(signatures.attach(data, group.school))  # setelah kode verifikasi: sidik tidak berubah


class PrintTemplateView(APIView):
    """GET/PUT ?document_type=rapor_semester : kertas, margin, teks tetap dokumen cetak. Ubah: admin."""

    permission_classes = [RaporAccess]

    def document_type(self, request):
        value = request.query_params.get("document_type") or printing.RAPOR_SEMESTER
        if value not in printing.DEFAULTS:
            raise ValidationError({"document_type": "Jenis dokumen tidak dikenal."})
        return value

    def get(self, request):
        school = require_school(request)
        document_type = self.document_type(request)
        return Response(
            {**printing.template_for(school, document_type), "defaults": printing.DEFAULTS[document_type],
             "text_options": printing.text_options(document_type), "documents": printing.DOCUMENT_LABELS}
        )  # fmt: skip

    def put(self, request):
        if not access.is_operator(request.user):
            raise PermissionDenied("Hanya admin yang dapat mengubah template cetak.")
        school = require_school(request)
        document_type = self.document_type(request)
        template = printing.save_template(school, document_type, request.data)
        return Response({**template, "defaults": printing.DEFAULTS[document_type],
                         "text_options": printing.text_options(document_type), "documents": printing.DOCUMENT_LABELS})  # fmt: skip
