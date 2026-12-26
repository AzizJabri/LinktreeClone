from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import AdminLoginForm
from .models import Profile, User

admin.site.login_form = AdminLoginForm


@admin.register(User)
class PinboardUserAdmin(UserAdmin):
    ordering = ("email",)
    search_fields = ("email", "first_name", "last_name")
    list_filter = ("is_active", "is_staff")
    list_display = ("email", "first_name", "last_name", "date_joined", "is_active", "is_staff")
    readonly_fields = ("last_login", "date_joined")
    fieldsets = (
        (None, {"fields": ("email", "password", "first_name", "last_name")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "first_name", "last_name", "password1", "password2")}),
    )


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("username", "user", "location")
    search_fields = ("username", "user__email")
    list_select_related = ("user",)
