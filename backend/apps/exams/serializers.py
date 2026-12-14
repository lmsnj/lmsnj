from rest_framework import serializers

from apps.accounts.models import Role, User
from apps.schools.context import SchoolOwnedSerializer

from .models import ExamCommittee, ExamEvent, ExamRequirement, RequirementChecker, RequirementKind


class ExamRequirementSerializer(serializers.ModelSerializer):
    """Syarat tambahan satu acara (dikelola admin). `checkers` = akun guru sekolah itu (petugas)."""

    event = serializers.PrimaryKeyRelatedField(queryset=ExamEvent.objects.none())
    checkers = serializers.PrimaryKeyRelatedField(queryset=User.objects.none(), many=True, required=False)
    checker_names = serializers.SerializerMethodField()
    result_count = serializers.SerializerMethodField()

    class Meta:
        model = ExamRequirement
        fields = [
            "id",
            "event",
            "order",
            "label",
            "description",
            "kind",
            "minimum",
            "unit",
            "allow_not_applicable",
            "checker",
            "checkers",
            "checker_names",
            "result_count",
        ]
        read_only_fields = ["order"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        school = self.context.get("school")
        if school is not None:
            self.fields["event"].queryset = ExamEvent.objects.filter(school=school)
            self.fields["checkers"].child_relation.queryset = User.objects.filter(
                role=Role.TEACHER, schools=school, is_active=True
            )

    def get_checker_names(self, obj):
        return [user.full_name for user in obj.checkers.all()]

    def get_result_count(self, obj):
        return obj.results.count()

    def validate_label(self, value):
        if not value.strip():
            raise serializers.ValidationError("Nama syarat wajib diisi.")
        return value.strip()

    def validate(self, attrs):
        def value(field, default=None):
            return attrs.get(field, getattr(self.instance, field, default))

        if self.instance and "event" in attrs and attrs["event"] != self.instance.event:
            raise serializers.ValidationError({"event": "Syarat tidak bisa dipindah ke acara lain."})
        kind = value("kind")
        if self.instance and kind != self.instance.kind and self.instance.results.exists():
            raise serializers.ValidationError(
                {"kind": "Jenis syarat tidak bisa diubah karena sudah ada isian siswa. Buat syarat baru."}
            )
        if kind == RequirementKind.NUMBER:
            if value("minimum") is None:
                raise serializers.ValidationError({"minimum": "Isi batas minimal untuk syarat berupa angka."})
        else:
            attrs["minimum"] = None
            attrs["unit"] = ""
        if value("checker") == RequirementChecker.USERS:
            checkers = attrs.get("checkers")
            if checkers is None and self.instance:
                checkers = list(self.instance.checkers.all())
            if not checkers:
                raise serializers.ValidationError({"checkers": "Pilih minimal satu petugas pemeriksa."})
        elif "checker" in attrs:
            attrs["checkers"] = []
        return attrs


class ExamEventSerializer(SchoolOwnedSerializer):
    grades = serializers.ListField(child=serializers.CharField(max_length=4), required=False)
    requirements = serializers.SerializerMethodField()

    class Meta:
        model = ExamEvent
        fields = [
            "id",
            "school",
            "name",
            "academic_year",
            "grades",
            "exam_start",
            "exam_end",
            "period_start",
            "period_end",
            "min_attendance",
            "count_excused",
            "min_task_rate",
            "min_average",
            "min_paid_quarter",
            "require_homeroom_check",
            "requirements",
            "card_note",
            "signer_title",
            "signer_name",
            "created_at",
        ]
        read_only_fields = ["created_at"]

    def get_requirements(self, obj):
        """Syarat tambahan (ringkas) + `mine`: pengguna ini petugas syarat tersebut."""
        request = self.context.get("request")
        user_id = request.user.id if request else None
        return [
            {
                "id": req.id,
                "label": req.label,
                "description": req.description,
                "kind": req.kind,
                "minimum": float(req.minimum) if req.minimum is not None else None,
                "unit": req.unit,
                "allow_not_applicable": req.allow_not_applicable,
                "checker": req.checker,
                "checker_names": [u.full_name for u in req.checkers.all()],
                "mine": any(u.id == user_id for u in req.checkers.all()),
            }
            for req in obj.requirements.all()
        ]

    def validate(self, attrs):
        school = self.instance.school if self.instance else attrs["school"]
        if "grades" in attrs:
            unknown = [g for g in attrs["grades"] if g not in school.grades]
            if unknown:
                raise serializers.ValidationError(
                    {"grades": f"Tingkat tidak ada di sekolah ini: {', '.join(unknown)}."}
                )
            # Urutkan sesuai urutan tingkat sekolah sekaligus membuang duplikat.
            attrs["grades"] = [g for g in school.grades if g in attrs["grades"]]

        def value(field):
            return attrs.get(field, getattr(self.instance, field, None))

        if value("exam_end") and value("exam_end") < value("exam_start"):
            raise serializers.ValidationError({"exam_end": "Tanggal selesai harus setelah tanggal mulai."})
        if value("period_start") and value("period_end") and value("period_end") < value("period_start"):
            raise serializers.ValidationError({"period_end": "Akhir periode harus setelah awal periode."})
        return attrs


class RequirementEntrySerializer(serializers.Serializer):
    """Isian satu syarat tambahan; field yang tidak dikirim tidak diubah."""

    requirement = serializers.IntegerField()
    checked = serializers.BooleanField(required=False)
    value = serializers.DecimalField(
        max_digits=7, decimal_places=2, required=False, allow_null=True, min_value=0
    )
    not_applicable = serializers.BooleanField(required=False)


class ParticipantRecordSerializer(serializers.Serializer):
    """Field yang tidak dikirim tidak diubah (sengaja tanpa default), lihat services.save_participants."""

    student = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role=Role.STUDENT))
    homeroom_checked = serializers.BooleanField(required=False)
    exempted = serializers.BooleanField(required=False)
    exemption_reason = serializers.CharField(max_length=200, required=False, allow_blank=True)
    room = serializers.CharField(max_length=50, required=False, allow_blank=True)
    requirements = RequirementEntrySerializer(many=True, required=False)


class ParticipantUpdateSerializer(serializers.Serializer):
    classroom = serializers.IntegerField()
    records = ParticipantRecordSerializer(many=True, allow_empty=False)


class ReorderRequirementsSerializer(serializers.Serializer):
    event = serializers.IntegerField()
    requirements = serializers.ListField(child=serializers.IntegerField(), allow_empty=False)


class ExamCommitteeSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = ExamCommittee
        fields = ["id", "user", "full_name", "username", "note", "created_at"]
        read_only_fields = ["created_at"]

    def validate_user(self, user):
        school = self.context["school"]
        if user.role != Role.TEACHER or not user.is_active or not user.schools.filter(pk=school.pk).exists():
            raise serializers.ValidationError("Pilih akun guru aktif di sekolah ini.")
        if (
            ExamCommittee.objects.filter(school=school, user=user)
            .exclude(pk=getattr(self.instance, "pk", None))
            .exists()
        ):
            raise serializers.ValidationError("Guru ini sudah menjadi panitia.")
        return user
