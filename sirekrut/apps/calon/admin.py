from django.contrib import admin

from .models import Calon, RiwayatFollowUp


class RiwayatInline(admin.TabularInline):
    model = RiwayatFollowUp
    extra = 0
    fields = ("tanggal", "petugas", "metode", "hasil", "status_lama", "status_baru")
    readonly_fields = fields
    can_delete = False


@admin.register(Calon)
class CalonAdmin(admin.ModelAdmin):
    list_display = ("nama", "sekolah", "periode", "status", "sumber", "no_wa_wali", "created_at")
    list_filter = ("sekolah", "periode", "status")
    search_fields = ("nama", "nama_wali", "no_wa_wali")
    exclude = ("sekolah",)
    inlines = [RiwayatInline]


@admin.register(RiwayatFollowUp)
class RiwayatFollowUpAdmin(admin.ModelAdmin):
    list_display = ("calon", "tanggal", "petugas", "metode", "status_lama", "status_baru", "sekolah")
    list_filter = ("sekolah", "metode")
    exclude = ("sekolah",)
