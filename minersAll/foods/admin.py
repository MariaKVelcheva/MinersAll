from django.contrib import admin

from minersAll.foods.models import Food, FoodGroup, FoodNutrient


class FoodNutrientInline(admin.TabularInline):
    model = FoodNutrient
    extra = 0


@admin.register(Food)
class FoodAdmin(admin.ModelAdmin):
    list_display = ("name_en", "name_fr", "ciqual_code", "group")
    list_filter = ("group",)
    search_fields = ("name_en", "name_fr", "ciqual_code")
    inlines = (FoodNutrientInline,)


@admin.register(FoodGroup)
class FoodGroupAdmin(admin.ModelAdmin):
    list_display = ("code", "name_en", "name_fr", "parent")
    search_fields = ("name_en", "name_fr", "code")

