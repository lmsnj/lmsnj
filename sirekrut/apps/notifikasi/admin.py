from django.contrib import admin

from .models import LogPesan, TemplatePesan


@admin.register(TemplatePesan)
class TemplatePesanAdmin(admin.ModelAdmin):
    list_display = ("kode", "sekolah", "updated_at")
    list_filter = ("sekolah", "kode")


@admin.register(LogPesan)
class LogPesanAdmin(admin.ModelAdmin):
    list_display = ("tujuan", "kode", "mode", "status", "dijadwalkan", "waktu_kirim", "percobaan", "sekolah")
    list_filter = ("sekolah", "mode", "status", "kode")
    search_fields = ("tujuan", "isi")
    readonly_fields = ("content_type", "object_id", "dibuat_oleh")
