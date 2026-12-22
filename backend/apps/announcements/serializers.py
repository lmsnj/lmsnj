from django.utils import timezone
from rest_framework import serializers

from apps.academics.models import TeachingAssignment
from apps.academics.selectors import teaching_assignments_for
from apps.accounts.models import Role
from apps.schools.context import SchoolOwnedSerializer, active_school

from .models import Announcement


class AnnouncementSerializer(SchoolOwnedSerializer):
    teaching_assignment = serializers.PrimaryKeyRelatedField(
        queryset=TeachingAssignment.objects.none(), allow_null=True, required=False
    )
    target_label = serializers.SerializerMethodField()
    author_name = serializers.CharField(source="author.full_name", read_only=True, default=None)
    author_role = serializers.CharField(source="author.role", read_only=True, default=None)
    can_edit = serializers.SerializerMethodField()
    read_count = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = [
            "id",
            "school",
            "title",
            "body",
            "teaching_assignment",
            "target_label",
            "is_pinned",
            "level",
            "show_popup",
            "popup_until",
            "read_count",
            "author_name",
            "author_role",
            "can_edit",
            "created_at",
            "updated_at",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None:
            # Admin boleh memilih kelas-mapel mana pun di sekolahnya; guru hanya yang ia ampu.
            self.fields["teaching_assignment"].queryset = teaching_assignments_for(
                request.user, active_school(request)
            )

    def get_target_label(self, obj):
        if obj.teaching_assignment is None:
            return "Seluruh sekolah"
        return f"{obj.teaching_assignment.subject.name} · {obj.teaching_assignment.classroom.name}"

    def get_can_edit(self, obj):
        user = self.context["request"].user
        return user.is_admin_role or obj.author_id == user.id

    def get_read_count(self, obj):
        """Jumlah siswa yang menekan "Saya mengerti"; hanya untuk yang boleh mengubah pengumuman ini."""
        # Pengumuman yang baru dibuat belum lewat annotate di queryset, jadi pasti belum ada pembaca.
        return getattr(obj, "read_count", 0) if self.get_can_edit(obj) else None

    def validate_popup_until(self, value):
        # Tanggal lama yang tidak diubah tetap boleh, agar pengumuman lama masih bisa diperbaiki.
        unchanged = self.instance is not None and self.instance.popup_until == value
        if value and not unchanged and value < timezone.localdate():
            raise serializers.ValidationError("Tanggal ini sudah lewat.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        target = attrs.get("teaching_assignment", getattr(self.instance, "teaching_assignment", None))
        if user.role == Role.TEACHER and target is None:
            raise serializers.ValidationError(
                {
                    "teaching_assignment": "Pilih kelas & mapel tujuan. Pengumuman seluruh sekolah dibuat oleh admin."
                }
            )
        return attrs
