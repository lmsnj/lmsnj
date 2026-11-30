from django.contrib import admin

from .models import BerkasPendaftaran, Pendaftaran, RiwayatStatusPendaftaran


class BerkasInline(admin.TabularInline):
    model = BerkasPendaftaran
    extra = 0
    fields = ("jenis", "nama_asli", "status_verifikasi", "catatan")
    readonly_fields = ("jenis", "nama_asli")  # berkas dibuka lewat panel (view berizin), bukan URL publik


class RiwayatInline(admin.TabularInline):
    model = RiwayatStatusPendaftaran
    extra = 0
    fields = ("waktu", "petugas", "status_lama", "status_baru", "catatan")
    readonly_fields = fields
    can_delete = False


@admin.register(Pendaftaran)
class PendaftaranAdmin(admin.ModelAdmin):
    list_display = ("no_pendaftaran", "nama_lengkap", "sekolah", "periode", "status", "jurusan_pilihan_1",
                    "diajukan_pada")
    list_filter = ("sekolah", "periode", "status")
    search_fields = ("no_pendaftaran", "nama_lengkap", "nisn")
    exclude = ("sekolah",)
    readonly_fields = ("no_pendaftaran", "diajukan_pada", "calon")
    inlines = [BerkasInline, RiwayatInline]
