from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from minersAll.accounts.models import HealthUser, Condition


@admin.register(HealthUser)
class HealthUserAdmin(UserAdmin):
    fieldsets = (
        (None, {"fields": ("username", "email", "password")}),
        ("Health profile", {
            "fields": (
                "date_of_birth",
                "sex",
                "activity_level",
                "unit_preference",
                "conditions",
            )
        }),
        ("Permissions", {
            "fields": (
                "is_active",
                "is_staff",
                "is_superuser",
                "groups",
                "user_permissions",
            )
        }),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (None, {"fields": ("email",)}),
    )
    list_display = ("username", "email", "is_staff", "date_joined")
    search_fields = ("username", "email")
    filter_horizontal = ("groups", "user_permissions", "conditions")


@admin.register(Condition)
class ConditionAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)

