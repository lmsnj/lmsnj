from django.contrib import admin

from .forms import SekolahForm
from .models import Gelombang, Jurusan, KuotaJurusan, PeriodeRekrutmen, Sekolah


@admin.register(Sekolah)
class SekolahAdmin(admin.ModelAdmin):
    form = SekolahForm
    list_display = ("nama", "slug", "jenjang", "kabupaten", "status_langganan", "tgl_berakhir_langganan")
    list_filter = ("jenjang", "status_langganan", "is_pesantren")
    search_fields = ("nama", "slug", "kabupaten")
    prepopulated_fields = {"slug": ("nama",)}

    def get_fields(self, request, obj=None):
        return list(SekolahForm.Meta.fields) + ["wa_token", "hapus_wa_token"]


class KuotaInline(admin.TabularInline):
    model = KuotaJurusan
    extra = 0
    fields = ("jurusan", "kuota")


class GelombangInline(admin.TabularInline):
    model = Gelombang
    extra = 0
    fields = ("nama", "tgl_buka", "tgl_tutup", "biaya_pendaftaran")


@admin.register(PeriodeRekrutmen)
class PeriodeAdmin(admin.ModelAdmin):
    list_display = ("nama", "sekolah", "tgl_mulai", "tgl_selesai", "target_total", "kebutuhan_calon", "is_aktif")
    list_filter = ("sekolah", "is_aktif")
    search_fields = ("nama", "sekolah__nama")
    inlines = [KuotaInline, GelombangInline]


@admin.register(Jurusan)
class JurusanAdmin(admin.ModelAdmin):
    list_display = ("kode", "nama", "sekolah", "urutan", "is_aktif")
    list_filter = ("sekolah", "is_aktif")
    search_fields = ("kode", "nama")


@admin.register(KuotaJurusan)
class KuotaJurusanAdmin(admin.ModelAdmin):
    list_display = ("jurusan", "periode", "kuota", "sekolah")
    list_filter = ("sekolah", "periode")
    exclude = ("sekolah",)


@admin.register(Gelombang)
class GelombangAdmin(admin.ModelAdmin):
    list_display = ("nama", "periode", "tgl_buka", "tgl_tutup", "biaya_pendaftaran", "sekolah")
    list_filter = ("sekolah", "periode")
    exclude = ("sekolah",)
