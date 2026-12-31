"""API Pengaturan Rapor (RPT-A01..A08). Semua di bawah /api/rapor/ dan disaring per sekolah aktif."""

from django.db import transaction
from django.db.models import Count
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import Classroom, Subject
from apps.accounts.models import Role, User
from apps.common.mixins import ProtectedDeleteMixin
from apps.schools.context import active_school, require_school

from . import access, class_subjects, services
from .access import CurriculumWrite, OperatorWrite, RaporAccess
from .models import (
    AcademicTerm,
    ClassGroup,
    ClassMember,
    Curriculum,
    DescriptionBank,
    Extracurricular,
    Predicate,
    Program,
    SchoolProfile,
    Signatory,
    Student,
    SubjectGroup,
)
from .serializers import (
    AcademicTermSerializer,
    ClassGroupSerializer,
    ClassMemberSerializer,
    CurriculumSerializer,
    DescriptionBankSerializer,
    ExtracurricularSerializer,
    PredicateSerializer,
    ProgramSerializer,
    SchoolProfileSerializer,
    SignatorySerializer,
    SubjectGroupSerializer,
)


class AccessView(APIView):
    """Untuk menu frontend; tidak memakai RaporAccess agar tetap menjawab saat fitur mati."""

    def get(self, request):
        return Response(access.access_for(request.user, active_school(request)))


class SchoolScopedViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """Dasar CRUD data rapor milik sekolah aktif."""

    pagination_class = None
    protected_message = "Data ini tidak dapat dihapus karena masih dipakai data rapor lain."

    def school(self):
        return require_school(self.request)

    def get_queryset(self):
        return self.queryset.filter(school=self.school())

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "school": self.school()}


class SchoolProfileView(APIView):
    """GET/PATCH profil sekolah untuk dokumen rapor. Belum ada = diisi dari identitas sekolah LMS."""

    permission_classes = [OperatorWrite]

    def profile(self, request):
        school = require_school(request)
        profile, _ = SchoolProfile.objects.get_or_create(school=school, defaults={"name": school.name})
        return profile

    def get(self, request):
        return Response(SchoolProfileSerializer(self.profile(request)).data)

    def patch(self, request):
        serializer = SchoolProfileSerializer(self.profile(request), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class SchoolProfileLogoView(APIView):
    permission_classes = [RaporAccess]

    def get(self, request):
        profile = SchoolProfile.objects.filter(school=require_school(request)).first()
        if profile is None or not profile.logo:
            raise Http404
        return FileResponse(profile.logo.open("rb"))


class SignatoryViewSet(SchoolScopedViewSet):
    queryset = Signatory.objects.all()
    serializer_class = SignatorySerializer
    permission_classes = [OperatorWrite]

    @action(detail=False, methods=["get"])
    def active(self, request):
        """?position=&date=YYYY-MM-DD -> pejabat yang menjabat pada tanggal itu."""
        from datetime import date

        position = request.query_params.get("position", "")
        try:
            on = (
                date.fromisoformat(request.query_params.get("date", ""))
                if request.query_params.get("date")
                else date.today()
            )
        except ValueError:
            raise ValidationError({"date": "Format tanggal: YYYY-MM-DD."})
        found = services.signatory_on(self.school(), position, on)
        if found is None:
            return Response(None)
        return Response({**SignatorySerializer(found).data, "from_lms": getattr(found, "from_lms", False)})

    @action(detail=False, methods=["get"], url_path="from-lms")
    def from_lms(self, request):
        """Pimpinan aktif di LMS yang otomatis dipakai bila Penanda Tangan untuk jabatan itu tidak diisi."""
        from apps.monitoring.models import Position

        items = []
        for _, label in Position.choices:
            found = services.lms_signatory(self.school(), label)
            if found:
                items.append({"position": found.position, "name": found.name, "id_label": found.id_label,
                              "id_number": found.id_number})  # fmt: skip
        return Response(items)


class AcademicTermViewSet(SchoolScopedViewSet):
    queryset = AcademicTerm.objects.all()
    serializer_class = AcademicTermSerializer
    permission_classes = [OperatorWrite]
    protected_message = "Semester ini tidak dapat dihapus karena sudah ada nilai rapor."

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .annotate(grade_count=Count("grades"))
            .order_by("-academic_year", "-semester")
        )

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        term = services.activate_term(self.get_object())
        return Response(self.get_serializer(term).data)


class ProgramViewSet(SchoolScopedViewSet):
    queryset = Program.objects.all()
    serializer_class = ProgramSerializer
    permission_classes = [OperatorWrite]


class ClassGroupViewSet(SchoolScopedViewSet):
    queryset = ClassGroup.objects.select_related("program", "homeroom_teacher", "classroom")
    serializer_class = ClassGroupSerializer
    permission_classes = [OperatorWrite]
    protected_message = "Rombel ini tidak dapat dihapus karena sudah ada nilai rapor."

    def get_queryset(self):
        queryset = access.visible_class_groups(self.request.user, self.school(), super().get_queryset())
        queryset = queryset.annotate(member_count=Count("members"))
        year = self.request.query_params.get("academic_year")
        if year:
            queryset = queryset.filter(academic_year=year)
        return queryset.order_by("-academic_year", "grade", "name")

    @action(detail=True, methods=["get"])
    def members(self, request, pk=None):
        # Hanya daftar nama; data pribadi siswa tidak ikut di sini.
        group = self.get_object()
        members = group.members.select_related("student").order_by("number", "student__full_name")
        return Response(ClassMemberSerializer(members, many=True).data)

    @action(detail=True, methods=["post"], url_path="add-members")
    @transaction.atomic
    def add_members(self, request, pk=None):
        """`students` = id siswa buku induk. Siswa yang sudah di rombel lain pada TA yang sama ditolak;
        pindahkan lewat `move-member` agar riwayatnya jelas."""
        group = self.get_object()
        ids = request.data.get("students") or []
        students = list(Student.objects.filter(school=self.school(), pk__in=ids))
        if len(students) != len(set(ids)):
            raise ValidationError({"students": "Ada siswa yang tidak ditemukan di buku induk sekolah ini."})
        taken = ClassMember.objects.filter(
            student__in=students, class_group__academic_year=group.academic_year
        ).exclude(class_group=group)
        if taken.exists():
            names = ", ".join(
                f"{m.student.full_name} ({m.class_group.name})"
                for m in taken.select_related("student", "class_group")
            )
            raise ValidationError({"students": f"Sudah terdaftar di rombel lain tahun ajaran ini: {names}."})
        next_number = (group.members.order_by("-number").values_list("number", flat=True).first() or 0) + 1
        added = 0
        for student in sorted(students, key=lambda s: s.full_name):
            _, created = ClassMember.objects.get_or_create(
                class_group=group, student=student, defaults={"school": group.school, "number": next_number}
            )
            if created:
                next_number += 1
                added += 1
        return Response({"added": added})

    @action(detail=True, methods=["post"], url_path="remove-members")
    def remove_members(self, request, pk=None):
        group = self.get_object()
        ids = request.data.get("students") or []
        if group.grades.filter(student_id__in=ids).exists():
            raise ValidationError(
                {"students": "Siswa yang sudah punya nilai di rombel ini tidak bisa dikeluarkan."}
            )
        removed, _ = group.members.filter(student_id__in=ids).delete()
        return Response({"removed": removed})

    @action(detail=True, methods=["post"], url_path="move-member")
    @transaction.atomic
    def move_member(self, request, pk=None):
        """Pindah rombel dalam TA yang sama. Baris lama dihapus jika belum ada nilai di rombel lama;
        jika sudah ada nilai, baris lama tetap ada sebagai riwayat."""
        group = self.get_object()
        target = get_object_or_404(ClassGroup, school=self.school(), pk=request.data.get("target"))
        member = get_object_or_404(ClassMember, class_group=group, student_id=request.data.get("student"))
        if target.pk == group.pk:
            raise ValidationError({"target": "Rombel tujuan sama dengan rombel asal."})
        if target.academic_year != group.academic_year:
            raise ValidationError({"target": "Pindah rombel hanya dalam tahun ajaran yang sama."})
        number = (target.members.order_by("-number").values_list("number", flat=True).first() or 0) + 1
        ClassMember.objects.get_or_create(
            class_group=target, student=member.student, defaults={"school": group.school, "number": number}
        )
        if not group.grades.filter(student=member.student).exists():
            member.delete()
        return Response({"moved": True})

    @action(detail=True, methods=["post"], url_path="renumber")
    @transaction.atomic
    def renumber(self, request, pk=None):
        """Nomor urut ulang menurut nama (urutan absen)."""
        group = self.get_object()
        for number, member in enumerate(
            group.members.select_related("student").order_by("student__full_name"), 1
        ):
            if member.number != number:
                member.number = number
                member.save(update_fields=["number"])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get", "put"], permission_classes=[CurriculumWrite])
    def subjects(self, request, pk=None):
        """Mapel yang diikuti rombel (RPT-A11). GET ?term=. PUT {term, excluded: [id mapel], confirm}."""
        group = self.get_object()
        data = request.query_params if request.method == "GET" else request.data
        term = get_object_or_404(
            AcademicTerm, school=self.school(), academic_year=group.academic_year, pk=data.get("term")
        )
        if request.method == "PUT":
            class_subjects.save(
                group, term, data.get("excluded"), request.user, confirm=data.get("confirm") is True
            )
        return Response(class_subjects.overview(group, term))


class SubjectGroupViewSet(SchoolScopedViewSet):
    queryset = SubjectGroup.objects.all()
    serializer_class = SubjectGroupSerializer
    permission_classes = [CurriculumWrite]
    protected_message = "Kelompok ini masih dipakai di struktur kurikulum."


class ExtracurricularViewSet(SchoolScopedViewSet):
    queryset = Extracurricular.objects.all()
    serializer_class = ExtracurricularSerializer
    permission_classes = [OperatorWrite]
    protected_message = "Ekstrakurikuler ini sudah dipakai siswa. Nonaktifkan saja."


class StructureViewSet(SchoolScopedViewSet):
    """Dasar struktur kurikulum & bank deskripsi: disaring ?academic_year= (bawaan tahun aktif) dan terkunci selama ada
    rapor Final yang memakainya."""

    permission_classes = [CurriculumWrite]

    def year(self, source):
        return source.get("academic_year") or services.default_year(self.school())

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params
        if self.action == "list":
            queryset = queryset.filter(academic_year=self.year(params))
        if params.get("program"):
            queryset = queryset.filter(program_id=params["program"])
        if params.get("semester_number"):
            queryset = queryset.filter(semester_number=params["semester_number"])
        return queryset

    def destroy(self, request, *args, **kwargs):
        item = self.get_object()
        services.ensure_structure_editable(item.program, item.semester_number, item.academic_year)
        return super().destroy(request, *args, **kwargs)


class CurriculumViewSet(StructureViewSet):
    queryset = Curriculum.objects.select_related("program", "subject", "subject_group", "teacher")
    serializer_class = CurriculumSerializer
    protected_message = "Mapel ini tidak dapat dihapus karena sudah ada nilai rapor."

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .order_by("program__order", "semester_number", "subject_group__order", "order", "id")
        )

    @action(detail=False, methods=["get"])
    def years(self, request):
        """?program=&semester_number=&academic_year= : pilihan tahun ajaran + rombel Final yang mengunci struktur itu."""
        school, params = self.school(), request.query_params
        counts = dict(
            Curriculum.objects.filter(school=school)
            .order_by()
            .values_list("academic_year")
            .annotate(n=Count("id"))
        )
        years = set(AcademicTerm.objects.filter(school=school).values_list("academic_year", flat=True))
        locked_by = []
        if params.get("program") and str(params.get("semester_number", "")).isdigit():
            program = get_object_or_404(Program, school=school, pk=params["program"])
            locked_by = services.final_groups(program, int(params["semester_number"]), self.year(params))
        return Response(
            {
                "years": [
                    {"academic_year": y, "curricula": counts.get(y, 0)} for y in sorted(years, reverse=True)
                ],
                "default": services.default_year(school),
                "locked_by": locked_by,
            }
        )

    @action(detail=False, methods=["post"], url_path="copy-year")
    def copy_year(self, request):
        """{from_year, to_year}: salin struktur + bank deskripsi semua jurusan & semester (yang sudah ada dilewati)."""
        school = self.school()
        years = set(AcademicTerm.objects.filter(school=school).values_list("academic_year", flat=True))
        for field in ("from_year", "to_year"):
            if request.data.get(field) not in years:
                raise ValidationError({field: "Pilih tahun ajaran."})
        return Response(services.copy_year(school, request.data["from_year"], request.data["to_year"]))

    @action(detail=False, methods=["get", "post"], url_path="subject-teachers")
    def subject_teachers(self, request):
        """GET ?term= : guru tiap mapel per tingkat (semua jurusan). POST {curricula: [id], teacher: id|null}."""
        school = self.school()
        if request.method == "POST":
            ids, teacher = request.data.get("curricula"), None
            if not isinstance(ids, list) or not all(type(i) is int for i in ids):
                raise ValidationError({"curricula": "Pilih minimal satu mapel."})
            if request.data.get("teacher"):
                teacher = User.objects.filter(
                    pk=request.data["teacher"], role=Role.TEACHER, is_active=True, schools=school
                ).first()
                if teacher is None:
                    raise ValidationError({"teacher": "Pilih guru aktif di sekolah ini."})
            return Response({"updated": services.assign_teacher(school, ids, teacher)})
        term = services.active_term(school)
        if term is None:
            return Response({"term": None, "rows": []})
        return Response({"term": str(term), "rows": services.subject_teachers(school, term)})

    @action(detail=False, methods=["post"], url_path="copy-semester")
    @transaction.atomic
    def copy_semester(self, request):
        """Salin struktur mapel jurusan dari semester lain (mapel yang sudah ada dilewati)."""
        program = get_object_or_404(Program, school=self.school(), pk=request.data.get("program"))
        try:
            source, target = int(request.data.get("from_semester")), int(request.data.get("to_semester"))
        except (TypeError, ValueError):
            raise ValidationError({"detail": "Semester asal dan tujuan wajib diisi."})
        if source == target:
            raise ValidationError({"detail": "Semester asal dan tujuan sama."})
        year = self.year(request.data)
        services.ensure_structure_editable(program, target, year)
        existing = set(
            Curriculum.objects.filter(
                program=program, semester_number=target, academic_year=year
            ).values_list("subject_id", flat=True)
        )
        copied = 0
        for item in Curriculum.objects.filter(program=program, semester_number=source, academic_year=year):
            if item.subject_id in existing:
                continue
            item.pk = None
            item.semester_number = target
            item.save()
            copied += 1
        return Response({"copied": copied})


class PredicateViewSet(SchoolScopedViewSet):
    queryset = Predicate.objects.all()
    serializer_class = PredicateSerializer
    permission_classes = [CurriculumWrite]

    def get_queryset(self):
        return super().get_queryset().order_by("-min_score")

    @action(detail=False, methods=["post"])
    def starter(self, request):
        """Isi awal predikat & kelompok mapel (hanya yang masih kosong)."""
        return Response({"created": services.create_starters(self.school())})


class DescriptionBankViewSet(StructureViewSet):
    queryset = DescriptionBank.objects.select_related("predicate", "curriculum__subject")
    serializer_class = DescriptionBankSerializer

    def get_queryset(self):
        return super().get_queryset().order_by("curriculum__order", "-predicate__min_score")

    @action(detail=False, methods=["post"], url_path="copy-semester")
    def copy_semester(self, request):
        program = get_object_or_404(Program, school=self.school(), pk=request.data.get("program"))
        try:
            source, target = int(request.data.get("from_semester")), int(request.data.get("to_semester"))
        except (TypeError, ValueError):
            raise ValidationError({"detail": "Semester asal dan tujuan wajib diisi."})
        copied = services.copy_descriptions(program, source, target, self.year(request.data))
        return Response({"copied": copied})


class OptionsView(APIView):
    """Pilihan dropdown pengaturan rapor (guru, mapel, kelas LMS sekolah aktif). Hanya nama &
    id: /api/users/ khusus admin, padahal Waka Kurikulum (akun guru) juga mengisi kurikulum."""

    permission_classes = [RaporAccess]

    def get(self, request):
        school = require_school(request)
        teachers = (
            User.objects.filter(schools=school, role__in=[Role.TEACHER, Role.ADMIN], is_active=True)
            .order_by("full_name")
            .values("id", "full_name", "role")
        )
        subjects = Subject.objects.filter(school=school).order_by("name").values("id", "code", "name")
        classrooms = (
            Classroom.objects.filter(school=school)
            .order_by("-academic_year", "grade", "name")
            .values("id", "name", "academic_year", "grade")
        )
        return Response(
            {
                "teachers": list(teachers),
                "subjects": list(subjects),
                "classrooms": list(classrooms),
                "grades": list(school.grades),
            }
        )
