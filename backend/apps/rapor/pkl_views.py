"""API PKL (RPT-E01..E03): /api/rapor/pkl/... dan /api/rapor/pkl-objectives/.

Akses: pengelola rapor, pimpinan, dan wali kelas melihat semua siswa rombel; operator & wali kelas mengubah semua isian;
guru pembimbing melihat & menilai siswa bimbingannya saja (tanpa mengubah penempatan/pembimbing)."""

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role, User
from apps.common.excel import is_dry_run, template_response
from apps.schools.context import require_school

from . import access, conversion, documents, grades, locks, pkl, pkl_excel, pkl_print, services, signatures
from .access import CurriculumWrite, RaporAccess
from .grade_views import resolve_term
from .models import AcademicTerm, ClassGroup, PklObjective, PklPlacement, Program


class PklContext:
    def __init__(self, request, data, edit=False, full=False):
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
        self.viewer = access.can_view_class_group(self.user, self.school, self.group)
        self.full_edit = access.can_edit_homeroom(self.user, self.group)
        self.mentor = PklPlacement.objects.filter(
            class_group=self.group, term=self.term, mentor=self.user
        ).exists()
        if not (self.viewer or self.full_edit or self.mentor):
            raise PermissionDenied(
                "PKL rombel ini hanya untuk wali kelas, guru pembimbing, dan pengelola rapor."
            )
        self.mentor_only = not (self.viewer or self.full_edit)
        if full and not self.full_edit:
            raise PermissionDenied("Hanya wali kelas rombel ini dan admin yang dapat melakukan ini.")
        if edit and not (self.full_edit or self.mentor):
            raise PermissionDenied("Anda tidak dapat mengubah data PKL rombel ini.")


class PklClassGroupsView(APIView):
    """GET ?term= : rombel yang boleh dibuka untuk PKL (melihat semua rombel / wali kelas / pembimbing)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        school = require_school(request)
        terms = list(AcademicTerm.objects.filter(school=school).order_by("-academic_year", "-semester"))
        term = resolve_term(school, request.query_params.get("term")) if terms else None
        groups = []
        if term:
            mentored = set(
                PklPlacement.objects.filter(term=term, mentor=request.user).values_list(
                    "class_group_id", flat=True
                )
            )
            for group in ClassGroup.objects.filter(
                school=school, academic_year=term.academic_year
            ).select_related("program"):
                if access.can_view_class_group(request.user, school, group) or group.id in mentored:
                    groups.append({"id": group.id, "name": group.name, "grade": group.grade,
                                   "program": group.program.code})  # fmt: skip
        return Response(
            {
                "term": term.id if term else None,
                "terms": [
                    {"id": t.id, "academic_year": t.academic_year, "semester": t.semester,
                     "semester_label": t.get_semester_display(), "is_active": t.is_active}
                    for t in terms
                ],  # fmt: skip
                "class_groups": sorted(groups, key=lambda g: (g["grade"], g["name"])),
            }
        )


class PklSheetView(APIView):
    """GET ?class_group=&term= : data PKL rombel. PUT {class_group, term, records}: simpan."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = PklContext(request, request.query_params)
        objectives, predicates, rows = pkl.sheet(ctx.group, ctx.term, ctx.user if ctx.mentor_only else None)
        editable = locks.is_editable(ctx.group, ctx.term)
        teachers = []
        if ctx.full_edit:
            teachers = list(
                User.objects.filter(role=Role.TEACHER, schools=ctx.school, is_active=True)
                .order_by("full_name")
                .values("id", "full_name")
            )
        return Response(
            {
                "class_group": {"id": ctx.group.id, "name": ctx.group.name, "program": ctx.group.program.code,
                                "program_id": ctx.group.program_id},
                "term": {"id": ctx.term.id, "academic_year": ctx.term.academic_year, "semester": ctx.term.semester,
                         "report_date": services.report_date_of(ctx.group, ctx.term)},
                "semester_number": services.semester_number(ctx.group, ctx.term),
                "state": locks.state_of(ctx.group, ctx.term),
                "can_edit": editable and (ctx.full_edit or ctx.mentor),
                "full_edit": editable and ctx.full_edit,
                "mentor_only": ctx.mentor_only,
                "objectives": [{"id": o.id, "order": o.order, "statement": o.statement} for o in objectives],
                "predicates": [{"name": p.name, "min_score": p.min_score, "max_score": p.max_score}
                               for p in predicates],
                "teachers": teachers,
                "curricula": [
                    {"id": c.id, "code": c.leger_code or c.subject.code, "subject_name": c.subject.name}
                    for c in grades.curricula_for(ctx.group, ctx.term)
                ],
                "students": rows,
            }
        )  # fmt: skip

    def put(self, request):
        ctx = PklContext(request, request.data, edit=True)
        records = request.data.get("records")
        if not isinstance(records, list):
            raise ValidationError({"records": "Kirim daftar data siswa."})
        saved = pkl.save_records(ctx.group, ctx.term, records, request.user, mentor_only=not ctx.full_edit)
        return Response({"saved": saved})


class PklCopyView(APIView):
    """POST {class_group, term, curriculum}: salin rata-rata PKL ke nilai rapor mapel PKL."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = PklContext(request, request.data, full=True)
        curriculum = next(
            (c for c in grades.curricula_for(ctx.group, ctx.term) if str(c.id) == str(request.data.get("curriculum"))),
            None,
        )  # fmt: skip
        if curriculum is None:
            raise ValidationError({"curriculum": "Pilih mapel PKL di struktur kurikulum semester ini."})
        return Response(pkl.copy_to_report(ctx.group, ctx.term, curriculum, request.user))


class PklExportView(APIView):
    """GET ?class_group=&term= : Leger PKL .xlsx (tata letak LEGER PKL lama + sheet CAPAIAN PKL)."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = PklContext(request, request.query_params)
        if ctx.mentor_only:
            raise PermissionDenied("Leger PKL hanya untuk wali kelas dan pengelola rapor.")
        name = f"LEGER PKL {ctx.group.name}.xlsx".replace(" ", "_")
        return template_response(pkl_excel.export(ctx.group, ctx.term), name)


class PklImportView(APIView):
    """POST multipart {class_group, term, file, dry_run}: impor Leger PKL (semua atau tidak sama sekali)."""

    permission_classes = [RaporAccess]

    def post(self, request):
        ctx = PklContext(request, request.data, full=True)
        locks.ensure_editable(ctx.group, ctx.term)
        return Response(
            pkl_excel.run_import(
                ctx.group, ctx.term, request.FILES.get("file"), request.user, is_dry_run(request)
            )
        )


class PklPrintView(APIView):
    """GET ?class_group=&term=&student= : data cetak Rapor PKL."""

    permission_classes = [RaporAccess]

    def get(self, request):
        ctx = PklContext(request, request.query_params)
        student = request.query_params.get("student")
        if ctx.mentor_only:
            mine = set(
                PklPlacement.objects.filter(
                    class_group=ctx.group, term=ctx.term, mentor=ctx.user
                ).values_list("student_id", flat=True)
            )
            ids = [int(student)] if student and student.isdigit() else list(mine)
            if not set(ids) <= mine:
                raise PermissionDenied("Siswa ini bukan bimbingan Anda.")
        else:
            ids = [student] if student else None
        version = conversion.clean_version(request.query_params.get("versi"))
        data = pkl_print.build(ctx.group, ctx.term, ids, version)
        if version == conversion.VERSION_PURE:
            return Response(data)  # dokumen internal: tanpa kode/QR verifikasi (RPT-I04)
        documents.attach(data, "rapor-pkl", ctx.group, ctx.term, request.user)
        return Response(signatures.attach(data, ctx.group.school))


class PklObjectivesView(APIView):
    """GET ?program= : TP PKL + deskripsi per predikat. POST {program, statement, descriptions}: tambah.
    PUT ?id= {statement, order, descriptions} / DELETE ?id= . Tulis: operator / Waka Kurikulum."""

    permission_classes = [CurriculumWrite]

    def program(self, request, value):
        return get_object_or_404(Program, school=require_school(request), pk=value)

    def get(self, request):
        program = self.program(request, request.query_params.get("program"))
        objectives = pkl.objectives_for(program)
        predicates = pkl.predicates_of(program.school)
        texts = pkl.description_lookup(objectives)
        return Response(
            {
                "predicates": [{"id": p.id, "name": p.name, "min_score": p.min_score, "max_score": p.max_score}
                               for p in predicates],
                "objectives": [pkl.objective_data(o, predicates, texts) for o in objectives],
            }
        )  # fmt: skip

    def post(self, request):
        program = self.program(request, request.data.get("program"))
        objective = pkl.save_objective(program.school, program, request.data)
        return Response({"id": objective.id}, status=201)

    def objective(self, request):
        return get_object_or_404(
            PklObjective, school=require_school(request), pk=request.query_params.get("id")
        )

    def put(self, request):
        objective = self.objective(request)
        pkl.save_objective(objective.school, objective.program, request.data, objective)
        return Response({"id": objective.id})

    def delete(self, request):
        objective = self.objective(request)
        if objective.grades.exclude(score__isnull=True).exists():
            raise ValidationError({"detail": "TP ini sudah punya nilai siswa sehingga tidak bisa dihapus."})
        objective.grades.all().delete()
        objective.delete()
        return Response(status=204)
