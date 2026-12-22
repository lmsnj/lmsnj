from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response

from apps.academics.selectors import teaching_assignments_for
from apps.accounts.models import Role
from apps.accounts.permissions import IsStudent
from apps.accounts.views import impersonator_id
from apps.schools.context import active_school

from .models import Announcement, AnnouncementRead
from .serializers import AnnouncementSerializer


def announcements_for(user, school):
    """Admin: semua di sekolah ini. Guru & siswa: pengumuman sekolah + pengumuman kelas-mapel miliknya."""
    queryset = Announcement.objects.filter(school=school)
    if user.is_admin_role:
        return queryset
    return queryset.filter(
        Q(teaching_assignment__isnull=True)
        | Q(teaching_assignment__in=teaching_assignments_for(user, school))
    )


class AnnouncementPermission(BasePermission):
    """Baca: semua user login. Buat: admin & guru. Ubah/hapus: penulisnya atau admin."""

    message = "Anda tidak memiliki akses untuk mengubah pengumuman ini."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return request.method in SAFE_METHODS or (user.is_admin_role or user.role == Role.TEACHER)

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return request.user.is_admin_role or obj.author_id == request.user.id


class AnnouncementViewSet(viewsets.ModelViewSet):
    serializer_class = AnnouncementSerializer
    permission_classes = [AnnouncementPermission]
    search_fields = ["title", "body"]

    def get_queryset(self):
        queryset = announcements_for(self.request.user, active_school(self.request)).select_related(
            "author", "teaching_assignment__subject", "teaching_assignment__classroom"
        )
        # ?teaching_assignment=<id> -> pengumuman kelas-mapel itu; ?teaching_assignment=school -> sekolah.
        target = self.request.query_params.get("teaching_assignment")
        if target == "school":
            queryset = queryset.filter(teaching_assignment__isnull=True)
        elif target:
            queryset = queryset.filter(teaching_assignment_id=target)
        # annotate(Count) membuat Meta.ordering diabaikan, jadi urutannya ditulis lagi.
        return queryset.annotate(read_count=Count("reads", distinct=True)).order_by(
            "-is_pinned", "-created_at"
        )

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @action(detail=False, permission_classes=[IsStudent])
    def popups(self, request):
        """Pop-up yang belum dikonfirmasi siswa ini, terlama dulu."""
        queryset = (
            self.get_queryset()
            .filter(show_popup=True)
            .filter(Q(popup_until__isnull=True) | Q(popup_until__gte=timezone.localdate()))
            .exclude(pk__in=AnnouncementRead.objects.filter(user=request.user).values("announcement"))
            .order_by("created_at")
        )
        return Response(self.get_serializer(queryset, many=True).data)

    @action(detail=True, methods=["post"], permission_classes=[IsStudent])
    def acknowledge(self, request, pk=None):
        """Tombol "Saya mengerti"."""
        announcement = self.get_object()
        # Super Admin yang "masuk sebagai" siswa tidak boleh menandai baca atas nama siswa itu.
        if not impersonator_id(request):
            AnnouncementRead.objects.get_or_create(announcement=announcement, user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)
