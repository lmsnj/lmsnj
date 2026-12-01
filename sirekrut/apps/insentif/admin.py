from django.contrib import admin

from .models import AturanInsentif, BonusCapaian, BuktiKlaim, JejakReferensi, KlaimInsentif, PencairanInsentif, SkemaInsentif


class AturanInline(admin.TabularInline):
    model = AturanInsentif
    extra = 0
    exclude = ("sekolah",)


class BonusInline(admin.TabularInline):
    model = BonusCapaian
    extra = 0
    exclude = ("sekolah",)


@admin.register(SkemaInsentif)
class SkemaAdmin(admin.ModelAdmin):
    list_display = ("periode", "sekolah", "is_aktif", "pemicu", "nominal_dasar", "masa_tunggu_hari")
    list_filter = ("sekolah", "is_aktif")
    inlines = [AturanInline, BonusInline]
    exclude = ("sekolah",)


class BuktiInline(admin.TabularInline):
    model = BuktiKlaim
    extra = 0
    exclude = ("sekolah",)


@admin.register(KlaimInsentif)
class KlaimAdmin(admin.ModelAdmin):
    list_display = ("calon", "perekrut", "status", "nominal_dasar", "nominal_bonus", "konfirmasi", "tgl_pemicu", "sekolah")
    list_filter = ("sekolah", "status", "konfirmasi")
    search_fields = ("calon__nama", "perekrut__nama")
    raw_id_fields = ("calon", "perekrut", "pencairan")
    readonly_fields = ("token_konfirmasi", "rincian", "diverifikasi_oleh", "diverifikasi_pada")
    inlines = [BuktiInline]
    exclude = ("sekolah",)


@admin.register(JejakReferensi)
class JejakAdmin(admin.ModelAdmin):
    list_display = ("calon", "perekrut", "kanal", "waktu", "petugas", "sekolah")
    list_filter = ("sekolah", "kanal")
    search_fields = ("calon__nama", "perekrut__nama")
    raw_id_fields = ("calon", "perekrut")
    exclude = ("sekolah",)

    def has_change_permission(self, request, obj=None):  # jejak = bukti, tidak diubah
        return False


@admin.register(PencairanInsentif)
class PencairanAdmin(admin.ModelAdmin):
    list_display = ("perekrut", "tanggal", "total", "metode", "petugas", "sekolah")
    list_filter = ("sekolah", "metode")
    raw_id_fields = ("perekrut",)
    exclude = ("sekolah",)
