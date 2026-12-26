from django.contrib import admin

from .models import Link, Page


class LinkInline(admin.TabularInline):
    model = Link
    extra = 0


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ("slug", "title", "user", "theme", "views", "created_at")
    list_filter = ("theme",)
    search_fields = ("slug", "title", "user__email")
    list_select_related = ("user",)
    raw_id_fields = ("user",)
    inlines = [LinkInline]
