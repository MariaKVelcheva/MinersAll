from django.contrib import admin

from minersAll.journal.models import FoodLog


@admin.register(FoodLog)
class FoodLogAdmin(admin.ModelAdmin):
    list_display = ("eaten_on", "user", "food", "grams")
    list_filter = ("eaten_on",)
    search_fields = ("user__username", "food__name_en")
    raw_id_fields = ("food",)

