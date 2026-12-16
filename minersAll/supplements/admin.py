from django.contrib import admin

from minersAll.supplements.models import Product, ProductIngredient, SupplementLog


class ProductIngredientInline(admin.TabularInline):
    model = ProductIngredient
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "brand", "dose_unit", "source", "owner")
    list_filter = ("source", "dose_unit")
    search_fields = ("name", "brand", "external_id")
    inlines = (ProductIngredientInline,)


@admin.register(SupplementLog)
class SupplementLogAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "units", "taken_on")
    list_filter = ("taken_on",)
    search_fields = ("product__name", "user__username")

