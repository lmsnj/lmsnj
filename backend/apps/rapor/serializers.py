from rest_framework import serializers

from apps.academics.models import Classroom, Subject
from apps.accounts.models import Role, User
from apps.common.images import LogoSerializerMixin
from apps.schools.context import SchoolOwnedSerializer

from . import services, students
from .models import (
    LEFT_STATUSES,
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


def school_of(serializer):
    """Sekolah aktif yang dititipkan view lewat context (atau HiddenField `school`)."""
    return serializer.context["school"]


def check_same_school(serializer, obj, label):
    if obj is not None and obj.school_id != school_of(serializer).id:
        raise serializers.ValidationError(f"{label} harus dari sekolah ini.")
    return obj


def structure_year(serializer, value):
    """Tahun ajaran struktur / bank deskripsi: tidak bisa dipindah; kosong = tahun semester aktif."""
    if serializer.instance:
        return serializer.instance.academic_year
    school = school_of(serializer)
    year = value or services.default_year(school)
    if not AcademicTerm.objects.filter(school=school, academic_year=year).exists():
        raise serializers.ValidationError(
            {"academic_year": "Tahun ajaran ini belum ada di Pengaturan > Tahun Ajaran & Semester."}
        )
    return year


def check_teacher(serializer, user, label="Guru"):
    if user is None:
        return None
    if (
        user.role not in (Role.TEACHER, Role.ADMIN)
        or not user.schools.filter(pk=school_of(serializer).pk).exists()
    ):
        raise serializers.ValidationError(f"{label} harus guru di sekolah ini.")
    return user


class SchoolProfileSerializer(LogoSerializerMixin, serializers.ModelSerializer):
    logo = serializers.FileField(write_only=True, required=False)
    remove_logo = serializers.BooleanField(write_only=True, required=False, default=False)
    has_logo = serializers.SerializerMethodField()

    class Meta:
        model = SchoolProfile
        fields = [
            "name",
            "npsn",
            "address",
            "village",
            "district",
            "regency",
            "province",
            "postal_code",
            "phone",
            "website",
            "email",
            "signing_city",
            "remedial_max_score",
            "promotion_max_low_subjects",
            "promotion_max_absent",
            "logo",
            "remove_logo",
            "has_logo",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]

    def get_has_logo(self, obj):
        return bool(obj.logo)

    def update(self, instance, validated_data):
        return self.save_logo(instance, validated_data)


class SignatorySerializer(SchoolOwnedSerializer):
    class Meta:
        model = Signatory
        fields = ["id", "school", "position", "name", "id_label", "id_number", "starts_on", "ends_on"]

    def validate(self, attrs):
        def value(field):
            return attrs.get(field, getattr(self.instance, field, None))

        services.check_signatory_period(
            school_of(self),
            value("position"),
            value("starts_on"),
            value("ends_on"),
            getattr(self.instance, "pk", None),
        )
        return attrs


class AcademicTermSerializer(SchoolOwnedSerializer):
    semester_label = serializers.CharField(source="get_semester_display", read_only=True)
    grade_count = serializers.IntegerField(read_only=True, default=0)
    # tanggal yang benar-benar dicetak: isian admin, atau otomatis mengikuti tahun lalu
    effective_report_date = serializers.SerializerMethodField()

    def get_effective_report_date(self, term):
        return services.term_report_date(term)

    class Meta:
        model = AcademicTerm
        fields = [
            "id",
            "school",
            "academic_year",
            "semester",
            "semester_label",
            "report_date",
            "effective_report_date",
            "is_active",
            "grade_count",
        ]
        read_only_fields = ["is_active"]
        validators = []  # pesan unik diganti di validate (bahasa Indonesia)

    def validate(self, attrs):
        year = attrs.get("academic_year", getattr(self.instance, "academic_year", None))
        semester = attrs.get("semester", getattr(self.instance, "semester", None))
        clash = AcademicTerm.objects.filter(school=school_of(self), academic_year=year, semester=semester)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError(
                {"semester": "Semester ini sudah ada di tahun ajaran tersebut."}
            )
        return attrs


class ProgramSerializer(SchoolOwnedSerializer):
    class Meta:
        model = Program
        fields = ["id", "school", "program_name", "concentration", "code", "order"]
        validators = []

    def validate_code(self, code):
        code = code.strip().upper()
        clash = Program.objects.filter(school=school_of(self), code=code)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("Singkatan jurusan sudah dipakai.")
        return code


class ClassGroupSerializer(SchoolOwnedSerializer):
    program = serializers.PrimaryKeyRelatedField(queryset=Program.objects.all())
    homeroom_teacher = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), allow_null=True, required=False
    )
    classroom = serializers.PrimaryKeyRelatedField(
        queryset=Classroom.objects.all(), allow_null=True, required=False
    )
    program_code = serializers.CharField(source="program.code", read_only=True)
    homeroom_teacher_name = serializers.CharField(
        source="homeroom_teacher.full_name", read_only=True, default=""
    )
    classroom_name = serializers.CharField(source="classroom.name", read_only=True, default="")
    member_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = ClassGroup
        fields = [
            "id",
            "school",
            "academic_year",
            "name",
            "grade",
            "phase",
            "program",
            "program_code",
            "homeroom_teacher",
            "homeroom_teacher_name",
            "classroom",
            "classroom_name",
            "member_count",
        ]
        validators = []

    def validate_program(self, program):
        return check_same_school(self, program, "Program keahlian")

    def validate_classroom(self, classroom):
        return check_same_school(self, classroom, "Kelas LMS")

    def validate_homeroom_teacher(self, user):
        return check_teacher(self, user, "Wali kelas")

    def validate_grade(self, grade):
        services.grade_index(school_of(self), grade)
        return grade

    def validate(self, attrs):
        year = attrs.get("academic_year", getattr(self.instance, "academic_year", None))
        name = attrs.get("name", getattr(self.instance, "name", None))
        clash = ClassGroup.objects.filter(school=school_of(self), academic_year=year, name=name)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError({"name": "Nama rombel sudah ada di tahun ajaran ini."})
        return attrs


class ClassMemberSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="student.full_name", read_only=True)
    nis = serializers.CharField(source="student.nis", read_only=True)
    nisn = serializers.CharField(source="student.nisn", read_only=True)
    gender = serializers.CharField(source="student.gender", read_only=True)

    class Meta:
        model = ClassMember
        fields = ["id", "student", "number", "full_name", "nis", "nisn", "gender"]


class SubjectGroupSerializer(SchoolOwnedSerializer):
    class Meta:
        model = SubjectGroup
        fields = ["id", "school", "name", "order"]
        validators = []

    def validate_name(self, name):
        clash = SubjectGroup.objects.filter(school=school_of(self), name__iexact=name.strip())
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("Nama kelompok sudah ada.")
        return name.strip()


class ExtracurricularSerializer(SchoolOwnedSerializer):
    class Meta:
        model = Extracurricular
        fields = ["id", "school", "name", "order", "is_active"]
        validators = []

    def validate_name(self, name):
        clash = Extracurricular.objects.filter(school=school_of(self), name__iexact=name.strip())
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError("Ekstrakurikuler ini sudah ada.")
        return name.strip()


class CurriculumSerializer(SchoolOwnedSerializer):
    program = serializers.PrimaryKeyRelatedField(queryset=Program.objects.all())
    subject = serializers.PrimaryKeyRelatedField(queryset=Subject.objects.all())
    subject_group = serializers.PrimaryKeyRelatedField(queryset=SubjectGroup.objects.all())
    teacher = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), allow_null=True, required=False)
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    subject_code = serializers.CharField(source="subject.code", read_only=True)
    subject_group_name = serializers.CharField(source="subject_group.name", read_only=True)
    teacher_name = serializers.CharField(source="teacher.full_name", read_only=True, default="")

    class Meta:
        model = Curriculum
        fields = [
            "id",
            "school",
            "program",
            "academic_year",
            "semester_number",
            "subject",
            "subject_name",
            "subject_code",
            "subject_group",
            "subject_group_name",
            "leger_code",
            "order",
            "teacher",
            "teacher_name",
            "weights",
        ]
        validators = []

    def validate_program(self, program):
        return check_same_school(self, program, "Program keahlian")

    def validate_subject(self, subject):
        return check_same_school(self, subject, "Mapel")

    def validate_subject_group(self, group):
        return check_same_school(self, group, "Kelompok mapel")

    def validate_teacher(self, user):
        return check_teacher(self, user)

    def validate_weights(self, value):
        try:
            return services.clean_weights(value)
        except Exception as error:  # ValidationError DRF dari services
            raise serializers.ValidationError(getattr(error, "detail", str(error)))

    def validate(self, attrs):
        def value(field):
            return attrs.get(field, getattr(self.instance, field, None))

        attrs["academic_year"] = year = structure_year(self, attrs.get("academic_year"))
        if self.instance:
            services.ensure_structure_editable(self.instance.program, self.instance.semester_number, year)
        services.ensure_structure_editable(value("program"), value("semester_number"), year)
        clash = Curriculum.objects.filter(
            program=value("program"),
            semester_number=value("semester_number"),
            subject=value("subject"),
            academic_year=year,
        )
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError(
                {"subject": "Mapel ini sudah ada di jurusan & semester tersebut."}
            )
        return attrs


class PredicateSerializer(SchoolOwnedSerializer):
    class Meta:
        model = Predicate
        fields = ["id", "school", "name", "min_score", "max_score"]
        validators = []

    def validate(self, attrs):
        def value(field):
            return attrs.get(field, getattr(self.instance, field, None))

        exclude = getattr(self.instance, "pk", None)
        if (
            Predicate.objects.filter(school=school_of(self), name__iexact=value("name"))
            .exclude(pk=exclude)
            .exists()
        ):
            raise serializers.ValidationError({"name": "Nama predikat sudah ada."})
        services.check_predicate_range(school_of(self), value("min_score"), value("max_score"), exclude)
        return attrs


class DescriptionBankSerializer(SchoolOwnedSerializer):
    program = serializers.PrimaryKeyRelatedField(queryset=Program.objects.all())
    curriculum = serializers.PrimaryKeyRelatedField(
        queryset=Curriculum.objects.all(), allow_null=True, required=False
    )
    predicate = serializers.PrimaryKeyRelatedField(queryset=Predicate.objects.all())

    class Meta:
        model = DescriptionBank
        fields = [
            "id",
            "school",
            "program",
            "academic_year",
            "semester_number",
            "curriculum",
            "predicate",
            "text",
        ]
        validators = []

    def validate_program(self, program):
        return check_same_school(self, program, "Program keahlian")

    def validate_predicate(self, predicate):
        return check_same_school(self, predicate, "Predikat")

    def validate(self, attrs):
        def value(field):
            return attrs.get(field, getattr(self.instance, field, None))

        curriculum = value("curriculum")
        if curriculum is not None:
            check_same_school(self, curriculum, "Mapel")
            attrs["academic_year"] = curriculum.academic_year
        else:
            attrs["academic_year"] = structure_year(self, attrs.get("academic_year"))
        year = attrs["academic_year"]
        if self.instance:
            services.ensure_structure_editable(self.instance.program, self.instance.semester_number, year)
        services.ensure_structure_editable(value("program"), value("semester_number"), year)
        if curriculum is not None and (
            curriculum.program_id != value("program").id
            or curriculum.semester_number != value("semester_number")
        ):
            raise serializers.ValidationError(
                {"curriculum": "Mapel harus dari jurusan & semester yang sama."}
            )
        clash = DescriptionBank.objects.filter(predicate=value("predicate"))
        if curriculum is not None:
            clash = clash.filter(curriculum=curriculum)
        else:
            clash = clash.filter(
                curriculum__isnull=True,
                program=value("program"),
                semester_number=value("semester_number"),
                academic_year=year,
            )
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError({"predicate": "Deskripsi untuk predikat ini sudah ada."})
        return attrs


class StudentSerializer(SchoolOwnedSerializer):
    """24 kolom buku induk + akun siswa. Semua isian dibersihkan dengan aturan yang sama dengan impor
    (students.clean_field), dan NISN / nomor induk kembar ditolak dengan nama siswa pemakainya."""

    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), allow_null=True, required=False)
    user_name = serializers.CharField(source="user.full_name", read_only=True, default="")
    username = serializers.CharField(source="user.username", read_only=True, default="")
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    class_group_name = serializers.SerializerMethodField()
    has_photo = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = [
            "id",
            "school",
            "user",
            "user_name",
            "username",
            *students.FIELD_NAMES,
            "entry_year",
            "status",
            "status_label",
            "left_date",
            "left_note",
            "class_group_name",
            "has_photo",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]
        validators = []
        # Isian buku induk dibersihkan sendiri di to_internal_value (wajib/tidaknya dicek di validate).
        extra_kwargs = {name: {"required": False} for name in students.FIELD_NAMES}

    def get_class_group_name(self, obj):
        # Diisi view lewat annotate/prefetch; tanpa itu kosong.
        return getattr(obj, "latest_group", "") or ""

    def get_has_photo(self, obj):
        # Path file tidak dikirim; foto diambil lewat /students/{id}/photo/.
        return bool(obj.photo)

    def to_internal_value(self, data):
        errors, cleaned = {}, {}
        for name in students.FIELD_NAMES:
            if name in data:
                try:
                    cleaned[name] = students.clean_field(name, data.get(name))
                except ValueError as error:
                    errors[name] = [str(error)]
        if errors:
            raise serializers.ValidationError(errors)
        rest = {k: v for k, v in data.items() if k not in students.FIELD_NAMES}
        value = super().to_internal_value(rest)
        value.update(cleaned)
        return value

    def validate_user(self, user):
        if user is None:
            return None
        if user.role != Role.STUDENT or not user.schools.filter(pk=school_of(self).pk).exists():
            raise serializers.ValidationError("Akun harus akun siswa di sekolah ini.")
        linked = Student.objects.filter(user=user)
        if self.instance:
            linked = linked.exclude(pk=self.instance.pk)
        if linked.exists():
            raise serializers.ValidationError(f"Akun ini sudah terhubung ke {linked.first().full_name}.")
        return user

    def validate(self, attrs):
        def value(name):
            return attrs.get(name, getattr(self.instance, name, "") if self.instance else "")

        if not value("full_name"):
            raise serializers.ValidationError({"full_name": "Nama wajib diisi."})
        clash = students.duplicates_in_db(
            school_of(self), value("nisn"), value("nis"), exclude_id=getattr(self.instance, "pk", None)
        )
        errors = {}
        if "nisn" in clash:
            errors["nisn"] = f"NISN sudah dipakai {', '.join(clash['nisn'])}."
        if "nis" in clash:
            errors["nis"] = f"Nomor induk sudah dipakai {', '.join(clash['nis'])}."
        if errors:
            raise serializers.ValidationError(errors)
        if value("status") not in LEFT_STATUSES:
            # tanggal & keterangan keluar hanya berarti untuk mutasi keluar / keluar (RPT-B04)
            attrs["left_date"], attrs["left_note"] = None, ""
        return attrs


class StudentPublicSerializer(serializers.ModelSerializer):
    """Untuk staf selain operator & wali kelas: tanpa alamat, telepon, dan data orang tua."""

    class_group_name = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    has_photo = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = [
            "id",
            *sorted(students.PUBLIC_FIELDS),
            "status",
            "status_label",
            "left_date",
            "class_group_name",
            "has_photo",
        ]

    def get_class_group_name(self, obj):
        return getattr(obj, "latest_group", "") or ""

    def get_has_photo(self, obj):
        return bool(obj.photo)
