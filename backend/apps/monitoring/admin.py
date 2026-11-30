from django.contrib import admin

from .models import ActivityLog, LeadershipAccess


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
