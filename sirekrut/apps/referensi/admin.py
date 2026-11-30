from django.contrib import admin

from .models import Perekrut


@admin.register(Perekrut)
class PerekrutAdmin(admin.ModelAdmin):
    list_display = ("nama", "kategori", "periode", "kode_ref", "is_aktif", "sekolah")
    list_filter = ("sekolah", "kategori", "is_aktif")
    search_fields = ("nama", "kode_ref", "no_wa")
    exclude = ("sekolah",)
    readonly_fields = ("kode_ref",)  # token dashboard sengaja tidak ditampilkan
