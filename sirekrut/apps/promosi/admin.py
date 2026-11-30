from django.contrib import admin

from .models import FAQ, FotoGaleri, KontenPromosi, SekolahAsal, Sumber, Testimoni


@admin.register(SekolahAsal)
class SekolahAsalAdmin(admin.ModelAdmin):
    list_display = ("nama", "jenjang", "kecamatan", "prioritas", "sekolah")
    list_filter = ("sekolah", "jenjang", "prioritas")
    search_fields = ("nama", "kecamatan", "nama_kontak")


@admin.register(Sumber)
class SumberAdmin(admin.ModelAdmin):
    list_display = ("nama", "jenis", "periode", "tanggal", "biaya", "kode_unik", "is_aktif", "sekolah")
    list_filter = ("sekolah", "jenis", "is_aktif")
    search_fields = ("nama", "kode_unik")
    exclude = ("sekolah",)
    readonly_fields = ("kode_unik",)


@admin.register(KontenPromosi)
class KontenPromosiAdmin(admin.ModelAdmin):
    list_display = ("sekolah", "hero_judul", "updated_at")


@admin.register(FotoGaleri)
class FotoGaleriAdmin(admin.ModelAdmin):
    list_display = ("__str__", "sekolah", "urutan")
    list_filter = ("sekolah",)


@admin.register(Testimoni)
class TestimoniAdmin(admin.ModelAdmin):
    list_display = ("nama", "keterangan", "sekolah", "is_tampil", "urutan")
    list_filter = ("sekolah", "is_tampil")


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ("pertanyaan", "sekolah", "urutan")
    list_filter = ("sekolah",)
