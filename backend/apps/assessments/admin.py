from django.contrib import admin

from .models import Answer, Assessment, Attempt, ProctorAction, Question


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ["title", "teaching_assignment", "due_at", "is_published"]
    list_filter = ["is_published"]
    search_fields = ["title"]
    inlines = [QuestionInline]


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ["assessment", "student", "started_at", "submitted_at", "score"]


admin.site.register(Answer)


@admin.register(ProctorAction)
class ProctorActionAdmin(admin.ModelAdmin):
    """Baca saja: riwayat tindakan pengawas."""

    list_display = ["created_at", "assessment", "student", "kind", "minutes", "actor"]
    list_filter = ["kind"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
