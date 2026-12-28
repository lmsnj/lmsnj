from django.contrib import admin

from . import models


@admin.register(models.Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ["full_name", "nis", "nisn", "school", "status"]
    list_filter = ["school", "status"]
    search_fields = ["full_name", "nis", "nisn"]


@admin.register(models.ClassGroup)
class ClassGroupAdmin(admin.ModelAdmin):
    list_display = ["name", "academic_year", "grade", "program", "school"]
    list_filter = ["school", "academic_year"]


@admin.register(models.ReportGrade)
class ReportGradeAdmin(admin.ModelAdmin):
    list_display = ["student", "curriculum", "term", "score", "official_score", "official_source", "source"]
    list_filter = ["source", "is_overridden", "official_source"]
    list_select_related = ["student", "curriculum__subject", "term"]


@admin.register(models.AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Log hanya dibaca: tidak bisa ditambah, diubah, atau dihapus dari admin."""

    list_display = ["created_at", "action", "user", "class_group", "term"]
    list_filter = ["action"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


for model in (
    models.SchoolProfile,
    models.Signatory,
    models.AcademicTerm,
    models.Program,
    models.SubjectGroup,
    models.Curriculum,
    models.Predicate,
    models.DescriptionBank,
    models.SemesterRecord,
    models.Extracurricular,
    models.StudentExtra,
    models.ReportStatus,
    models.PrintTemplate,
    models.GradeHistory,
    models.TeacherScore,
):
    admin.site.register(model)


@admin.register(models.Graduation)
class GraduationAdmin(admin.ModelAdmin):
    list_display = ["student", "status", "graduation_date", "certificate_number", "school"]
    list_filter = ["school", "status"]
    search_fields = ["student__full_name", "certificate_number", "transcript_number", "letter_number"]


@admin.register(models.Promotion)
class PromotionAdmin(admin.ModelAdmin):
    list_display = ["student", "class_group", "status", "target_group", "school"]
    list_filter = ["school", "status"]
    search_fields = ["student__full_name"]


@admin.register(models.DocumentIssue)
class DocumentIssueAdmin(admin.ModelAdmin):
    """Baca saja: dokumen terbit hanya dibuat saat cetak dan dicabut lewat aplikasi (riwayat tidak boleh diubah)."""

    list_display = ["code", "kind", "student_name", "number", "issued_at", "revoked_at", "school"]
    list_filter = ["school", "kind"]
    search_fields = ["code", "student_name", "number"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.ConversionRule)
class ConversionRuleAdmin(admin.ModelAdmin):
    """Aturan dikelola lewat Pengaturan > Aturan Konversi Nilai (agar tercatat di log & nilai dihitung ulang);
    di admin Django hanya dibaca."""

    list_display = ["school", "scope", "grade", "program", "subject", "effective_from", "order", "kind"]
    list_filter = ["school", "scope", "kind"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
