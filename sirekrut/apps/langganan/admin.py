from django.contrib import admin

from .models import PerpanjanganLangganan


@admin.register(PerpanjanganLangganan)
class PerpanjanganLanggananAdmin(admin.ModelAdmin):
    list_display = ("sekolah", "mulai", "berakhir", "jumlah_bulan", "nominal", "dibuat_oleh", "created_at")
    list_filter = ("sekolah",)
