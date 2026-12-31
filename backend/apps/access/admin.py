from django.contrib import admin

from .models import AccessChange, AccessGrant


@admin.register(AccessGrant)
class AccessGrantAdmin(admin.ModelAdmin):
    list_display = ["school", "position", "user", "is_full", "updated_at"]
    list_filter = ["school", "position"]
    raw_id_fields = ["user"]


@admin.register(AccessChange)
class AccessChangeAdmin(admin.ModelAdmin):
    """Riwayat hanya untuk dibaca."""

    list_display = ["school", "target", "description", "changed_by", "changed_at"]
    list_filter = ["school"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
