from django.contrib import admin

from .models import Announcement


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = [
        "title",
        "teaching_assignment",
        "author",
        "level",
        "show_popup",
        "is_pinned",
        "created_at",
    ]
    list_filter = ["is_pinned", "level", "show_popup"]
    search_fields = ["title", "body"]
