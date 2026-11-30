from django.contrib import admin

from .models import Acara, PesertaAcara


class PesertaInline(admin.TabularInline):
    model = PesertaAcara
    extra = 0
    fields = ("calon", "hadir", "waktu_hadir")
    readonly_fields = ("calon",)


@admin.register(Acara)
class AcaraAdmin(admin.ModelAdmin):
    list_display = ("nama", "jenis", "tanggal", "lokasi", "kuota_peserta", "is_publik", "sekolah")
    list_filter = ("sekolah", "jenis", "is_publik")
    search_fields = ("nama", "lokasi")
    exclude = ("sekolah",)
    inlines = [PesertaInline]


@admin.register(PesertaAcara)
class PesertaAcaraAdmin(admin.ModelAdmin):
    list_display = ("calon", "acara", "hadir", "waktu_hadir", "sekolah")
    list_filter = ("sekolah", "hadir")
    exclude = ("sekolah",)
