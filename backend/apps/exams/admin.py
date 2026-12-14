from django.contrib import admin

from .models import ExamCommittee, ExamEvent, ExamParticipant, ExamRequirement, ExamRequirementResult


@admin.register(ExamEvent)
class ExamEventAdmin(admin.ModelAdmin):
    list_display = ["name", "school", "academic_year", "exam_start"]
    list_filter = ["school", "academic_year"]
    search_fields = ["name"]


@admin.register(ExamParticipant)
class ExamParticipantAdmin(admin.ModelAdmin):
    list_display = ["student", "event", "homeroom_checked", "exempted", "room"]
    list_filter = ["event", "exempted"]
    search_fields = ["student__full_name", "student__nis"]
    list_select_related = ["student", "event"]


@admin.register(ExamRequirement)
class ExamRequirementAdmin(admin.ModelAdmin):
    list_display = ["label", "event", "kind", "checker", "order"]
    list_filter = ["event", "kind", "checker"]
    filter_horizontal = ["checkers"]


@admin.register(ExamRequirementResult)
class ExamRequirementResultAdmin(admin.ModelAdmin):
    list_display = ["student", "requirement", "checked", "value", "not_applicable", "updated_by"]
    list_filter = ["requirement"]
    search_fields = ["student__full_name", "student__nis"]
    list_select_related = ["student", "requirement", "updated_by"]


@admin.register(ExamCommittee)
class ExamCommitteeAdmin(admin.ModelAdmin):
    list_display = ["user", "school", "note", "created_at"]
    list_filter = ["school"]
