from django import forms
from django.utils.translation import gettext_lazy as _

from minersAll.journal.models import FoodLog
from minersAll.supplements.models import Product, SupplementLog


class FoodLogForm(forms.ModelForm):

    class Meta:
        model = FoodLog
        fields = ("food", "grams")


class ProductChoiceField(forms.ModelChoiceField):

    def label_from_instance(self, product):
        return f"{product} ({product.get_dose_unit_display()})"


class SupplementLogForm(forms.ModelForm):

    class Meta:
        model = SupplementLog
        fields = ("product", "units")
        field_classes = {"product": ProductChoiceField}
        widgets = {
            "units": forms.NumberInput(attrs={"min": "0.01", "step": "any"}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # Only products this user may log: their own and imported ones.
        self.fields["product"].queryset = Product.objects.visible_to(user)
        self.fields["product"].empty_label = _("Choose a product")
        self.fields["units"].initial = 1

