from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.utils.translation import gettext_lazy as _

from minersAll.nutrients.models import Nutrient, NutrientForm
from minersAll.supplements.models import Product, ProductIngredient


EXTRA_INGREDIENTS = 5

KIND_LABELS = {
    Nutrient.Kind.MINERAL: _("Minerals"),
    Nutrient.Kind.VITAMIN: _("Vitamins"),
    Nutrient.Kind.MACRONUTRIENT: _("Macronutrients"),
}


def ingredient_choices():
    """One option per nutrient, or one per form where the form matters.

    Values are "nutrient-<id>" or "form-<id>", so a form can only ever be
    chosen together with its own nutrient. Grouped by kind for the dropdown.
    """
    nutrients = (
        Nutrient.objects.filter(kind__in=KIND_LABELS, component_of=None)
        .prefetch_related("forms")
        .order_by("kind", "display_order", "name")
    )
    groups = {kind: [] for kind in KIND_LABELS}
    for nutrient in nutrients:
        nutrient_forms = list(nutrient.forms.all())
        if nutrient_forms:
            for form in nutrient_forms:
                label = f"{nutrient.name}: {form.name} · {nutrient.base_unit}"
                groups[nutrient.kind].append((f"form-{form.pk}", label))
        else:
            groups[nutrient.kind].append((f"nutrient-{nutrient.pk}", f"{nutrient.name} · {nutrient.short_unit}"))
    return [("", "—")] + [(KIND_LABELS[kind], options) for kind, options in groups.items() if options]


class ProductForm(forms.ModelForm):

    class Meta:
        model = Product
        fields = ("name", "brand", "dose_unit")


class IngredientForm(forms.ModelForm):
    ingredient = forms.ChoiceField(label=_("Ingredient"))

    class Meta:
        model = ProductIngredient
        fields = ("amount_per_unit",)
        widgets = {
            "amount_per_unit": forms.NumberInput(attrs={"min": "0.001", "step": "any"}),
        }

    def __init__(self, *args, choices=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ingredient"].choices = choices
        self.fields["amount_per_unit"].label = _("Amount per dose unit")
        self.fields["amount_per_unit"].help_text = ""
        if self.instance.pk:
            self.initial["ingredient"] = (
                f"form-{self.instance.form_id}" if self.instance.form_id else f"nutrient-{self.instance.nutrient_id}"
            )

    def clean_ingredient(self):
        kind, _separator, pk = self.cleaned_data["ingredient"].partition("-")
        if kind == "form":
            form = NutrientForm.objects.select_related("nutrient").get(pk=pk)
            self.instance.nutrient, self.instance.form = form.nutrient, form
        else:
            self.instance.nutrient, self.instance.form = Nutrient.objects.get(pk=pk), None
        return self.cleaned_data["ingredient"]


class BaseIngredientFormSet(BaseInlineFormSet):

    def clean(self):
        super().clean()
        # The database refuses the same nutrient twice, but Django's formset
        # check skips rows where a unique field is empty (magnesium has no
        # form), so the error would only appear at save time, as a crash.
        # Check here instead, with a readable message.
        seen = set()
        for form in self.forms:
            if not form.cleaned_data or form.cleaned_data.get("DELETE"):
                continue
            key = form.cleaned_data.get("ingredient")
            if key in seen:
                raise forms.ValidationError(_("Each ingredient can appear only once."))
            seen.add(key)


IngredientFormSet = inlineformset_factory(
    Product,
    ProductIngredient,
    form=IngredientForm,
    formset=BaseIngredientFormSet,
    extra=EXTRA_INGREDIENTS,
    min_num=1,
    validate_min=True,
    can_delete=True,
)

