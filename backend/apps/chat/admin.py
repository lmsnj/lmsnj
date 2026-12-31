from django.contrib import admin

from .models import Conversation, Message


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ["__str__", "last_message_at"]
    list_select_related = ["user_a", "user_b", "classroom"]
    search_fields = ["user_a__full_name", "user_b__full_name", "classroom__name"]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ["conversation", "sender", "created_at", "read_at", "deleted_at"]
    raw_id_fields = ["reply_to"]
    search_fields = ["body"]
