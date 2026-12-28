"""API Nilai Rapor (RPT-C01..C05): /api/rapor/grades/..."""

import io

from django.shortcuts import get_object_or_404
from openpyxl import Workbook
from openpyxl.styles import Font
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.excel import HEADER_FILL, is_dry_run, open_workbook, template_response
from apps.schools.context import require_school

from . import access, analysis, conversion, grade_form, grades, leger, locks, services, students
from .access import RaporAccess
from .models import AcademicTerm, ClassGroup, GradeSource


def resolve_term(school, value):
    if value:
        return get_object_or_404(AcademicTerm, school=school, pk=value)
    term = services.active_term(school)
    if term is None:
        raise ValidationError({"detail": "Belum ada semester aktif (Pengaturan > Tahun Ajaran & Semester)."})
    return term


class GradeContext:
    """Rombel + semester + mapel yang boleh dilihat & diubah pengguna ini."""

    def __init__(self, request, data):
        self.user = request.user
        self.school = require_school(request)
        self.group = get_object_or_404(
            ClassGroup.objects.select_related("program", "school"),
            school=self.school,
            pk=data.get("class_group"),
        )
        self.term = resolve_term(self.school, data.get("term"))
        if self.term.academic_year != self.group.academic_year:
            raise ValidationError({"term": "Semester harus pada tahun ajaran rombel ini."})
        all_curricula = grades.curricula_for(self.group, self.term)
        if access.can_view_class_group(self.user, self.school, self.group):
            self.curricula = all_curricula
        else:
            self.curricula = [c for c in all_curricula if access.teaches(self.user, self.group, c)]
            if not self.curricula:
                raise PermissionDenied("Anda bukan wali kelas atau guru mapel di rombel ini.")
        self.editable = {c.id: c for c in self.curricula if access.can_edit_grade(self.user, self.group, c)}


def curriculum_info(curriculum, editable, owners):
    return {
        "id": curriculum.id,
        "subject_name": curriculum.subject.name,
        "leger_code": curriculum.leger_code or curriculum.subject.code,
        "subject_group": curriculum.subject_group.name,
        "subject_group_id": curriculum.subject_group_id,
        "weights": curriculum.weights,
        "teacher_name": ", ".join(owner.full_name for owner in owners),
        "can_edit": curriculum.id in editable,
    }


class GradeSheetView(APIView):
    """GET ?class_group=&term= : layar nilai satu rombel. PUT {class_group, term, records}: simpan."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = GradeContext(request, request.query_params)
        rows, predicates = grades.sheet(ctx.group, ctx.term, ctx.curricula)
        teachers = access.class_teachers([ctx.group.classroom_id])
        return Response(
            {
                "class_group": {
                    "id": ctx.group.id,
                    "name": ctx.group.name,
                    "grade": ctx.group.grade,
                    "phase": ctx.group.phase,
                    "academic_year": ctx.group.academic_year,
                    "has_classroom": ctx.group.classroom_id is not None,
                    "program": ctx.group.program.code,
                },
                "term": {
                    "id": ctx.term.id,
                    "academic_year": ctx.term.academic_year,
                    "semester": ctx.term.semester,
                    "semester_label": ctx.term.get_semester_display(),
                    "report_date": services.report_date_of(ctx.group, ctx.term),
                },
                "semester_number": services.semester_number(ctx.group, ctx.term),
                "state": locks.state_of(ctx.group, ctx.term),  # selain draft = tabel nilai tidak bisa diisi
                "curricula": [
                    curriculum_info(c, ctx.editable, access.owners_of(ctx.group, c, teachers))
                    for c in ctx.curricula
                ],
                "predicates": [
                    {"name": p.name, "min_score": p.min_score, "max_score": p.max_score} for p in predicates
                ],
                "students": rows,
            }
        )

    def put(self, request):
        ctx = GradeContext(request, request.data)
        records = request.data.get("records")
        if not isinstance(records, list):
            raise ValidationError({"records": "Kirim daftar nilai."})
        saved = grades.save_records(ctx.group, ctx.term, ctx.editable, records, request.user)
        return Response({"saved": saved})


class GradePullView(APIView):
    """POST {class_group, term, curricula?}: tarik nilai dari asesmen LMS (hanya mapel yang boleh diubah)."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = GradeContext(request, request.data)
        wanted = request.data.get("curricula")
        targets = [c for c in ctx.editable.values() if not wanted or c.id in wanted]
        if not targets:
            raise PermissionDenied("Tidak ada mapel yang boleh Anda ubah di rombel ini.")
        return Response(grades.pull_lms(ctx.group, ctx.term, targets, request.user))


class GradeClassGroupsView(APIView):
    """GET ?term=: rombel yang boleh dibuka pengguna untuk nilai (+ semester yang tersedia)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        school = require_school(request)
        terms = list(AcademicTerm.objects.filter(school=school).order_by("-academic_year", "-semester"))
        term = resolve_term(school, request.query_params.get("term")) if terms else None
        result = []
        if term:
            for group in ClassGroup.objects.filter(
                school=school, academic_year=term.academic_year
            ).select_related("program", "homeroom_teacher"):
                if access.can_view_class_group(request.user, school, group):
                    role = "all"
                else:
                    mine = [
                        c for c in grades.curricula_for(group, term) if access.teaches(request.user, group, c)
                    ]
                    if not mine:
                        continue
                    role = "teacher"
                result.append(
                    {
                        "id": group.id,
                        "name": group.name,
                        "grade": group.grade,
                        "program": group.program.code,
                        "homeroom_teacher_name": (
                            group.homeroom_teacher.full_name if group.homeroom_teacher else ""
                        ),
                        "access": role,
                    }
                )
        return Response(
            {
                "term": term.id if term else None,
                "terms": [
                    {
                        "id": t.id,
                        "academic_year": t.academic_year,
                        "semester": t.semester,
                        "semester_label": t.get_semester_display(),
                        "is_active": t.is_active,
                    }
                    for t in terms
                ],
                "class_groups": sorted(result, key=lambda g: (g["grade"], g["name"])),
                # tahun ajaran yang punya rombel: untuk petunjuk bila semester terpilih tidak punya rombel
                "group_years": sorted(
                    set(ClassGroup.objects.filter(school=school).values_list("academic_year", flat=True)),
                    reverse=True,
                ),
            }
        )


IMPORT_HEADERS = ["No", "Nomor Induk", "NISN", "Nama", "Nilai", "Deskripsi (kosong = otomatis)"]


class GradeTemplateView(APIView):
    """GET ?class_group=&term=&curriculum= : Excel nilai satu mapel (C02), terisi nilai sekarang."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = GradeContext(request, request.query_params)
        curriculum = next(
            (c for c in ctx.curricula if str(c.id) == request.query_params.get("curriculum")), None
        )
        if curriculum is None:
            raise ValidationError({"curriculum": "Pilih mapel di rombel ini."})
        rows, _ = grades.sheet(ctx.group, ctx.term, [curriculum])
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = (curriculum.leger_code or curriculum.subject.code)[:31]
        sheet.append([f"{curriculum.subject.name} - {ctx.group.name} - {ctx.term}"])
        sheet["A1"].font = Font(bold=True)
        sheet.append(IMPORT_HEADERS)
        for cell in sheet[2]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = HEADER_FILL
        for row in rows:
            cell = row["cells"][str(curriculum.id)]
            sheet.append(
                [
                    row["number"],
                    row["nis"],
                    row["nisn"],
                    row["full_name"],
                    cell["score"],
                    cell["description"] if cell["description_edited"] else "",
                ]
            )
        for letter, width in zip("ABCDEF", (6, 14, 14, 32, 8, 60)):
            sheet.column_dimensions[letter].width = width
        buffer = io.BytesIO()
        workbook.save(buffer)
        name = f"nilai-{ctx.group.name}-{curriculum.leger_code or curriculum.subject.code}.xlsx".replace(
            " ", "_"
        )
        return template_response(buffer.getvalue(), name)


class GradeImportView(APIView):
    """POST multipart {class_group, term, curriculum, file, dry_run}: impor nilai satu mapel (C02).
    Siswa dicocokkan NISN -> nomor induk -> nama. Semua atau tidak sama sekali."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = GradeContext(request, request.data)
        curriculum = ctx.editable.get(int(request.data.get("curriculum") or 0))
        if curriculum is None:
            raise PermissionDenied("Anda tidak dapat mengubah nilai mapel ini.")
        members = grades.members_of(ctx.group, ctx.term)
        by_nisn = {m.student.nisn: m.student for m in members if m.student.nisn}
        by_nis = {m.student.nis: m.student for m in members if m.student.nis}
        by_name = {m.student.full_name.lower(): m.student for m in members}
        workbook = open_workbook(request.FILES.get("file"))
        sheet = workbook.worksheets[0]
        records, report, errors = [], [], []
        for number, row in enumerate(sheet.iter_rows(min_row=3, values_only=True, max_row=500), start=3):
            row = list(row) + [None] * 6
            name = students.text(row[3])
            if not name and not row[2] and not row[1]:
                continue
            nisn = ""
            try:
                nisn = students.clean_nisn(row[2])
            except ValueError:
                pass
            student = by_nisn.get(nisn) or by_nis.get(students.text(row[1])) or by_name.get(name.lower())
            if student is None:
                errors.append(f"Baris {number}: {name or nisn} bukan anggota rombel ini.")
                continue
            raw = students.text(row[4])
            if raw and not (raw.isdigit() and 0 <= int(raw) <= 100):
                errors.append(f"Baris {number}: nilai {raw} harus bilangan bulat 0-100.")
                continue
            record = {
                "student": student.id,
                "curriculum": curriculum.id,
                "score": int(raw) if raw else None,
                "source": GradeSource.IMPORT,
            }
            description = students.text(row[5])
            if description:
                record["description"] = description
            records.append(record)
            report.append({"row": number, "full_name": student.full_name, "score": record["score"]})
        workbook.close()
        if errors:
            raise ValidationError({"records": errors})
        if not is_dry_run(request):
            grades.save_records(ctx.group, ctx.term, ctx.editable, records, request.user)
        return Response({"dry_run": is_dry_run(request), "rows": report})


class GradeFormView(APIView):
    """GET ?term= : mapel & kelas yang bisa diisi pengguna lewat Form Nilai Guru + aturan pengolahannya (RPT-C07)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        school = require_school(request)
        term = resolve_term(school, request.query_params.get("term"))
        return Response(
            {
                "term": term.id,
                "rules": grade_form.rules_for(school),
                "subjects": grade_form.overview(request.user, school, term),
            }
        )


class GradeFormDownloadView(APIView):
    """GET ?term=&subject= : Excel form nilai, satu lembar per kelas. `subject` kosong = semua mapel guru itu."""

    permission_classes = [RaporAccess]

    def get(self, request):
        school = require_school(request)
        term = resolve_term(school, request.query_params.get("term"))
        subject = request.query_params.get("subject") or ""
        if (subject and not subject.isdigit()) or (not subject and access.is_operator(request.user)):
            raise ValidationError({"subject": "Pilih mapel."})
        return template_response(
            *grade_form.build(request.user, school, term, int(subject) if subject else None)
        )


class GradeFormImportView(APIView):
    """POST multipart {term, file, dry_run}: periksa / simpan form nilai (semua lembar di file)."""

    permission_classes = [RaporAccess]

    def post(self, request):
        school = require_school(request)
        term = resolve_term(school, request.data.get("term"))
        return Response(
            grade_form.run_import(request.user, school, term, request.FILES.get("file"), is_dry_run(request))
        )


class LegerContext:
    """Leger hanya untuk yang melihat semua mapel rombel: operator, Kepala Sekolah/Waka, wali kelasnya."""

    def __init__(self, request):
        school = require_school(request)
        params = request.query_params
        self.group = get_object_or_404(
            ClassGroup.objects.select_related("program", "school"),
            school=school,
            pk=params.get("class_group"),
        )
        if not access.can_view_class_group(request.user, school, self.group):
            raise PermissionDenied("Leger hanya untuk wali kelas rombel ini dan pengelola rapor.")
        self.term = resolve_term(school, params.get("term"))
        if self.term.academic_year != self.group.academic_year:
            raise ValidationError({"term": "Semester harus pada tahun ajaran rombel ini."})


class LegerView(APIView):
    """GET ?class_group=&term= : leger satu rombel (RPT-F01)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = LegerContext(request)
        version = conversion.clean_version(request.query_params.get("versi"))
        return Response(leger.build(ctx.group, ctx.term, version))


class LegerExportView(APIView):
    """GET ?class_group=&term= : leger .xlsx dengan tata letak LEGER SMT lama."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = LegerContext(request)
        # ekspor untuk e-Rapor/Dapodik = nilai resmi (bawaan); ?versi=murni = salinan internal bertanda (RPT-I04)
        version = conversion.clean_version(request.query_params.get("versi"))
        data = leger.build(ctx.group, ctx.term, version)
        suffix = "" if version == conversion.VERSION_OFFICIAL else " MURNI INTERNAL"
        name = f"LEGER SMT {data['semester_number']} {ctx.group.name}{suffix}.xlsx".replace(" ", "_")
        return template_response(leger.export(data), name)


class AnalysisView(APIView):
    """GET ?class_group=&term= : analisis nilai rombel (RPT-H04); akses sama dengan leger."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = LegerContext(request)
        return Response(analysis.build(ctx.group, ctx.term, grades.curricula_for(ctx.group, ctx.term)))


class AnalysisExportView(APIView):
    """GET ?class_group=&term= : analisis nilai .xlsx (sheet Analisis Mapel + Peringkat)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = LegerContext(request)
        data = analysis.build(ctx.group, ctx.term, grades.curricula_for(ctx.group, ctx.term))
        name = f"ANALISIS SMT {data['semester_number']} {ctx.group.name}.xlsx".replace(" ", "_")
        return template_response(analysis.export(data), name)


class RemedialView(APIView):
    """GET ?class_group=&term= : siswa perlu remedial per mapel (RPT-H05); guru mapel hanya mapelnya.
    Nilai remedial dimasukkan lewat POST /api/rapor/grades/pull/ (H06)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = GradeContext(request, request.query_params)
        data = analysis.remedial_list(ctx.group, ctx.term, ctx.curricula)
        for subject in data["subjects"]:
            subject["can_edit"] = subject["id"] in ctx.editable
        return Response(data)
