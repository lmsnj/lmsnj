from django.contrib import admin

from .models import TargetBulanan, TargetSumber, TemplatePetaJalan, TemplateTugas, Tugas


class TemplateTugasInline(admin.TabularInline):
    model = TemplateTugas
    extra = 1
    fields = ("bulan_relatif", "durasi_bulan", "urutan", "judul", "kategori", "deskripsi")


@admin.register(TemplatePetaJalan)
class TemplatePetaJalanAdmin(admin.ModelAdmin):
    list_display = ("nama", "is_default", "is_aktif", "jumlah_tugas")
    list_filter = ("is_default", "is_aktif")
    inlines = [TemplateTugasInline]

    @admin.display(description="jumlah tugas")
    def jumlah_tugas(self, obj):
        return obj.daftar_tugas.count()


@admin.register(TargetBulanan)
class TargetBulananAdmin(admin.ModelAdmin):
    list_display = ("periode", "bulan", "target_calon_kumulatif", "target_pendaftar_kumulatif", "sekolah")
    list_filter = ("sekolah", "periode")
    exclude = ("sekolah",)


@admin.register(TargetSumber)
class TargetSumberAdmin(admin.ModelAdmin):
    list_display = ("periode", "jenis_sumber", "target_calon", "sekolah")
    list_filter = ("sekolah", "periode", "jenis_sumber")
    exclude = ("sekolah",)


@admin.register(Tugas)
class TugasAdmin(admin.ModelAdmin):
    list_display = ("judul", "periode", "bulan", "tgl_tenggat", "penanggung_jawab", "status", "sekolah")
    list_filter = ("sekolah", "periode", "status", "kategori")
    search_fields = ("judul", "deskripsi")
    exclude = ("sekolah",)
    readonly_fields = ("selesai_pada",)
