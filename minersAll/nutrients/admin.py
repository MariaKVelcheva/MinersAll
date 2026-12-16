from django.contrib import admin

from minersAll.nutrients.models import (
    EnergyIncrement,
    EnergyRequirement,
    IntakeRange,
    Nutrient,
    NutrientForm,
    NutrientRequirement,
    Source,
    UpperLimit,
)


class NutrientRequirementInline(admin.TabularInline):
    model = NutrientRequirement
    extra = 0


class UpperLimitInline(admin.TabularInline):
    model = UpperLimit
    fk_name = "nutrient"
    extra = 0


class IntakeRangeInline(admin.TabularInline):
    model = IntakeRange
    extra = 0


@admin.register(Nutrient)
class NutrientAdmin(admin.ModelAdmin):
    list_display = ("name", "symbol", "kind", "unit", "atomic_number", "component_of")
    list_filter = ("kind",)
    search_fields = ("name", "code", "symbol")
    prepopulated_fields = {"code": ("name",)}
    inlines = (NutrientRequirementInline, UpperLimitInline, IntakeRangeInline)


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ("title", "year")
    search_fields = ("title",)


@admin.register(EnergyRequirement)
class EnergyRequirementAdmin(admin.ModelAdmin):
    list_display = ("sex", "age_range", "pal", "mj_per_day")
    list_filter = ("sex", "pal")


@admin.register(EnergyIncrement)
class EnergyIncrementAdmin(admin.ModelAdmin):
    list_display = ("condition", "mj_per_day", "note")


@admin.register(NutrientForm)
class NutrientFormAdmin(admin.ModelAdmin):
    list_display = ("name", "nutrient", "code", "factor", "component")
    list_filter = ("nutrient",)

