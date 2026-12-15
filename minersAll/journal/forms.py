from __future__ import annotations

from django import forms
from django.utils.translation import gettext_lazy as _

from minersAll.journal.models import FoodLog


class FoodLogForm(forms.ModelForm):

    class Meta:
        model = FoodLog
        fields = ("food", "grams")
        error_messages = {
            "food": {
                "required": _("Choose a food from the list."),
                "invalid_choice": _("That food is no longer available."),
            },
            "grams": {
                "required": _("Enter a weight of at least 0.1 g."),
                "invalid": _("Enter a valid weight in grams."),
                "min_value": _("Enter a weight of at least 0.1 g."),
                "max_digits": _("Weight cannot exceed 99,999.9 g."),
                "max_decimal_places": _("Enter weight to at most one decimal place."),
            },
        }

    def first_error_message(self) -> str:
        for field_errors in self.errors.values():
            if field_errors:
                return str(field_errors[0])
        return _("Enter a weight of at least 0.1 g.")

