from django.contrib import admin

from .models import PendaftaranPerekrut, Perekrut


@admin.register(PendaftaranPerekrut)
class PendaftaranPerekrutAdmin(admin.ModelAdmin):
    list_display = ("nama", "kategori", "no_wa", "status", "created_at", "sekolah")
    list_filter = ("sekolah", "status", "kategori")
    search_fields = ("nama", "no_wa", "username")
    exclude = ("sekolah", "password_hash")


@admin.register(Perekrut)
class PerekrutAdmin(admin.ModelAdmin):
    list_display = ("nama", "kategori", "periode", "kode_ref", "is_aktif", "sekolah")
    list_filter = ("sekolah", "kategori", "is_aktif")
    search_fields = ("nama", "kode_ref", "no_wa")
    exclude = ("sekolah",)
    readonly_fields = ("kode_ref",)  # token dashboard sengaja tidak ditampilkan
