from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Profil

User = get_user_model()


class ProfilInline(admin.StackedInline):
    model = Profil
    can_delete = False
    fields = ("peran", "sekolah", "no_wa")
    verbose_name_plural = "Profil (peran & sekolah)"


@admin.register(Profil)
class ProfilAdmin(admin.ModelAdmin):
    list_display = ("user", "peran", "sekolah", "no_wa")
    list_filter = ("peran", "sekolah")
    search_fields = ("user__username", "user__first_name", "user__email", "no_wa")
    autocomplete_fields = ()


admin.site.unregister(User)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [ProfilInline]
    list_display = ("username", "first_name", "email", "peran", "sekolah", "is_active")

    @admin.display(description="peran")
    def peran(self, obj):
        return obj.profil.get_peran_display() if hasattr(obj, "profil") else "-"

    @admin.display(description="sekolah")
    def sekolah(self, obj):
        return getattr(getattr(obj, "profil", None), "sekolah", None) or "-"

    def get_inline_instances(self, request, obj=None):
        # Saat membuat user baru, profil dibuat otomatis oleh sinyal; inline tampil saat ubah.
        if obj is None:
            return []
        return super().get_inline_instances(request, obj)
