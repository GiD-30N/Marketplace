"""The support team's view of profiles and support cases (/admin/)."""

from django.contrib import admin

from .models import Profile, SupportCase


@admin.register(SupportCase)
class SupportCaseAdmin(admin.ModelAdmin):
    list_display = ["id", "topic", "user", "order", "status", "created_at"]
    list_filter = ["status", "topic"]
    search_fields = ["user__email", "message"]
    readonly_fields = ["user", "topic", "order", "message", "created_at", "updated_at"]
    fields = ["user", "topic", "order", "message", "created_at", "reply", "status", "updated_at"]

    def save_model(self, request, obj, form, change):
        # Writing a reply marks an open case as answered.
        if obj.reply.strip() and obj.status == SupportCase.OPEN:
            obj.status = SupportCase.ANSWERED
        super().save_model(request, obj, form, change)

    def has_add_permission(self, request):
        return False  # cases come from users, on the site


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "delivery_area"]
    search_fields = ["user__email"]
