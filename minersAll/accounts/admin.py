from __future__ import annotations

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.translation import gettext_lazy as _

from minersAll.accounts.models import Condition, HealthUser


@admin.register(HealthUser)
class HealthUserAdmin(UserAdmin):
    fieldsets = (
        (None, {"fields": ("username", "email", "password")}),
        (_("Health profile"), {
            "fields": (
                "date_of_birth",
                "sex",
                "activity_level",
                "extra_energy_kcal",
                "conditions",
            )
        }),
        (_("Display preferences"), {
            "fields": (
                "unit_preference",
                "show_high_gi_warnings",
            )
        }),
        (_("Permissions"), {
            "fields": (
                "is_active",
                "is_staff",
                "is_superuser",
                "groups",
                "user_permissions",
            )
        }),
        (_("Important dates"), {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (None, {"fields": ("email",)}),
    )
    list_display = ("username", "email", "is_staff", "date_joined")
    search_fields = ("username", "email")
    filter_horizontal = ("groups", "user_permissions", "conditions")


@admin.register(Condition)
class ConditionAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "sex")
    search_fields = ("name", "code")

