from django import forms

from minersAll.journal.models import FoodLog


class FoodLogForm(forms.ModelForm):

    class Meta:
        model = FoodLog
        fields = ("food", "grams")

