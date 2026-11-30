from django.contrib import admin

from .models import ActivityLog, LeadershipAccess, Letterhead, TeacherContact, WarningLetter


@admin.register(LeadershipAccess)
class LeadershipAccessAdmin(admin.ModelAdmin):
    list_display = ["user", "position", "school", "is_active"]
    list_filter = ["school", "position", "is_active"]
    search_fields = ["user__full_name", "user__username"]
    autocomplete_fields = ["user"]


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    """Baca saja: log adalah catatan, tidak diubah tangan."""

    list_display = ["created_at", "user", "role", "action", "school"]
    list_filter = ["school", "action", "role"]
    search_fields = ["user__full_name", "user__username"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Letterhead)
class LetterheadAdmin(admin.ModelAdmin):
    list_display = ["school", "city", "npsn"]


@admin.register(TeacherContact)
class TeacherContactAdmin(admin.ModelAdmin):
    list_display = ["user", "whatsapp"]
    search_fields = ["user__full_name", "user__username", "whatsapp"]


@admin.register(WarningLetter)
class WarningLetterAdmin(admin.ModelAdmin):
    """Baca saja: surat resmi tidak diubah tangan (batalkan lewat aplikasi)."""

    list_display = ["number", "teacher", "level", "status", "issued_on", "read_at"]
    list_filter = ["school", "level", "status"]
    search_fields = ["number", "teacher__full_name"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
