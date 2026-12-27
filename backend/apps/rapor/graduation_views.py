"""API kelulusan, Leger Tabulasi, Transkrip & SKL (Tahap 3 langkah 3b): /api/rapor/graduation/...

Akses: melihat = pengelola rapor, pimpinan, wali kelas rombel (sama dengan leger). Status lulus = wali kelas rombel,
admin, Waka Kurikulum. Tanggal, nomor (buat berurutan / impor) = admin & Waka Kurikulum."""

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.excel import is_dry_run, template_response
from apps.schools.context import require_school

from . import (
    access,
    buku_induk_print,
    conversion,
    documents,
    graduation,
    graduation_excel,
    graduation_print,
    signatures,
)
from .access import RaporAccess
from .models import ClassGroup


class GraduationContext:
    def __init__(self, request, data):
        self.user = request.user
        self.school = require_school(request)
        self.group = get_object_or_404(
            ClassGroup.objects.select_related("program", "school", "homeroom_teacher"),
            school=self.school,
            pk=data.get("class_group"),
        )
        if not access.can_view_class_group(self.user, self.school, self.group):
            raise PermissionDenied("Data kelulusan hanya untuk wali kelas rombel ini dan pengelola rapor.")
        self.full = access.is_curriculum_lead(self.user, self.school)
        self.status = self.full or access.can_edit_homeroom(self.user, self.group)

    def require_full(self):
        if not self.full:
            raise PermissionDenied("Hanya admin atau Waka Kurikulum yang dapat melakukan ini.")


class GraduationClassGroupsView(APIView):
    """GET ?year=&purpose=promotion : tahun ajaran yang punya rombel + rombel yang boleh dibuka (tingkat akhir
    ditandai). `purpose=promotion` (tab Kenaikan Kelas): bawaan = tahun terbaru yang rombel bukan tingkat akhirnya sudah berisi siswa.
    """

    permission_classes = [RaporAccess]

    def get(self, request):
        school = require_school(request)
        years = sorted(
            set(ClassGroup.objects.filter(school=school).values_list("academic_year", flat=True)),
            reverse=True,
        )
        year = request.query_params.get("year") or (years[0] if years else "")
        if request.query_params.get("purpose") == "promotion" and not request.query_params.get("year"):
            last = school.grades[-1] if school.grades else None
            year = (
                ClassGroup.objects.filter(school=school, members__isnull=False).exclude(grade=last)
                .order_by("-academic_year").values_list("academic_year", flat=True).first()
            ) or year  # fmt: skip
        groups = []
        for group in ClassGroup.objects.filter(school=school, academic_year=year).select_related(
            "program", "school"
        ):
            if access.can_view_class_group(request.user, school, group):
                groups.append({"id": group.id, "name": group.name, "grade": group.grade,
                               "program": group.program.code, "final_grade": graduation.is_final_grade(group)})  # fmt: skip
        # tingkat akhir dulu (yang paling sering dibuka di menu ini)
        groups.sort(key=lambda g: (not g["final_grade"], g["grade"], g["name"]))
        return Response({"year": year, "years": years, "class_groups": groups})


class GraduationSheetView(APIView):
    """GET ?class_group= : lembar kelulusan + nilai akhir. PUT {class_group, records}: simpan."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = GraduationContext(request, request.query_params)
        data = graduation.tabulation(ctx.group, conversion.clean_version(request.query_params.get("versi")))
        final_grade = graduation.is_final_grade(ctx.group)
        return Response(
            {
                "class_group": {"id": ctx.group.id, "name": ctx.group.name, "grade": ctx.group.grade,
                                "academic_year": ctx.group.academic_year, "program": ctx.group.program.code},
                "final_grade": final_grade,
                "can_edit_status": final_grade and ctx.status,
                "can_edit_all": final_grade and ctx.full,
                "statuses": [{"value": v, "label": label} for v, label in graduation.GraduationStatus.choices],
                **data,
            }
        )  # fmt: skip

    def put(self, request):
        ctx = GraduationContext(request, request.data)
        if not ctx.status:
            raise PermissionDenied("Anda tidak dapat mengubah data kelulusan rombel ini.")
        changed = graduation.save_records(ctx.group, request.data.get("records"), ctx.user, full=ctx.full)
        return Response({"changed": changed})


class GraduationNumbersView(APIView):
    """POST {class_group, field: transcript_number|letter_number, start, overwrite}: buat nomor berurutan."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = GraduationContext(request, request.data)
        ctx.require_full()
        changed = graduation.generate_numbers(
            ctx.group, request.data.get("field"), request.data.get("start"), ctx.user,
            overwrite=bool(request.data.get("overwrite")),
        )  # fmt: skip
        return Response({"changed": changed})


class GraduationExportView(APIView):
    """GET ?class_group= : Leger Tabulasi Nilai (.xlsx)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = GraduationContext(request, request.query_params)
        name = ctx.group.name.replace(" ", "_")
        version = conversion.clean_version(request.query_params.get("versi"))
        suffix = "" if version == conversion.VERSION_OFFICIAL else "_MURNI_INTERNAL"
        return template_response(
            graduation_excel.export(ctx.group, version), f"LEGER_NILAI_{name}{suffix}.xlsx"
        )


class GraduationImportView(APIView):
    """POST multipart {class_group, file, dry_run}: nomor ijazah & nomor surat dari Leger Nilai."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = GraduationContext(request, request.data)
        ctx.require_full()
        file = request.FILES.get("file")
        if file is None:
            raise ValidationError({"file": "Pilih file Excel."})
        return Response(graduation_excel.run_import(ctx.group, file, ctx.user, dry_run=is_dry_run(request)))


DOCUMENT_KINDS = ("transkrip-nilai", "skl", "hasil-belajar")


class GraduationPrintView(APIView):
    """GET ?class_group=&kind=transkrip-rapor|transkrip-nilai|skl|hasil-belajar&student= : data cetak."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = GraduationContext(request, request.query_params)
        kind = request.query_params.get("kind")
        if kind not in graduation_print.KINDS:
            raise ValidationError({"kind": "Jenis dokumen tidak dikenal."})
        if kind in ("transkrip-nilai", "skl") and not graduation.is_final_grade(ctx.group):
            raise ValidationError({"detail": "Transkrip Nilai dan SKL hanya untuk rombel tingkat akhir."})
        student = request.query_params.get("student")
        version = conversion.clean_version(request.query_params.get("versi"))
        data = graduation_print.build(ctx.group, kind, [student] if student else None, version)
        # versi murni = dokumen internal: tanpa kode/QR verifikasi (RPT-I04)
        if (
            kind in DOCUMENT_KINDS and version == conversion.VERSION_OFFICIAL
        ):  # Transkrip Rapor hanya rekap, tanpa kode verifikasi
            documents.attach(data, kind, ctx.group, None, request.user)
        return Response(signatures.attach(data, ctx.group.school))  # versi murni dilewati di dalamnya


class GraduationAlumniView(APIView):
    """POST {class_group}: siswa berstatus Lulus menjadi alumni (status buku induk Lulus). Admin / Waka Kurikulum."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = GraduationContext(request, request.data)
        ctx.require_full()
        return Response(graduation.make_alumni(ctx.group, ctx.user))


class BukuIndukPrintView(APIView):
    """GET ?class_group=&kind=buku-induk|cover&student= : data cetak Buku Induk / Cover (langkah 3d). Berisi data
    pribadi siswa, jadi hanya admin dan wali kelas rombel itu."""

    permission_classes = [RaporAccess]

    def get(self, request):
        school = require_school(request)
        group = get_object_or_404(
            ClassGroup.objects.select_related("school"),
            school=school,
            pk=request.query_params.get("class_group"),
        )
        if not access.can_edit_homeroom(request.user, group):
            raise PermissionDenied("Buku induk hanya dapat dicetak admin dan wali kelas rombel ini.")
        kind = request.query_params.get("kind")
        if kind not in buku_induk_print.KINDS:
            raise ValidationError({"kind": "Jenis dokumen tidak dikenal."})
        student = request.query_params.get("student")
        return Response(
            signatures.attach(buku_induk_print.build(group, kind, [student] if student else None), school)
        )
